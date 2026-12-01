#!/usr/bin/env python3
"""On Deck v1 — stdlib-only FinishLynx EVT display + experimental LSS listener."""
import argparse
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import re
import socket
import threading
import time
from collections import defaultdict
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent


def parse_evt(raw):
    # FinishLynx-style event header: event,round,heat,name... ; athlete: ,bib,lane,last,first,team
    result = {}
    active = None
    count = 0
    reader = csv.reader(io.StringIO(raw.decode('utf-8-sig', errors='replace'), newline=''))
    for number, row in enumerate(reader, 1):
        if not row or not any(x.strip() for x in row) or row[0].lstrip().startswith(';'):
            continue
        if len(row) >= 4 and all(row[i].strip().isdigit() for i in (0, 1, 2)):
            event, rnd, heat = (int(row[i].strip()) for i in (0, 1, 2))
            if not row[3].strip():
                raise ValueError(f'Line {number}: missing event description')
            active = (event, rnd, heat)
            if active in result:
                raise ValueError(f'Line {number}: duplicate event/round/section {active}')
            result[active] = {'event':event,'round':rnd,'section':heat,'name':row[3].strip(),'entries':[]}
            count += 1
        elif row[0].strip() == '' and len(row) >= 6 and active is not None:
            bib, lane, last, first = (row[x].strip() for x in (1,2,3,4))
            team = ','.join(row[5:]).strip()  # defensively handle unquoted commas in a team
            if not bib and not last and not first:
                continue
            if not lane.isdigit():
                raise ValueError(f'Line {number}: invalid lane {lane!r}')
            short = ((first[:1] + '. ') if first else '') + last
            result[active]['entries'].append({'lane':int(lane),'bib':bib,'athlete':short.strip(),'team':team,'first':first,'last':last})
        else:
            raise ValueError(f'Line {number}: unrecognized record shape')
    if not count:
        raise ValueError('No event headers found')
    totals = defaultdict(set)
    for (e,r,h) in result:
        totals[(e,r)].add(h)
    for key, event in result.items():
        event['total_sections'] = len(totals[key[:2]])
        event['entries'].sort(key=lambda x:(x['lane'],x['bib']))
    return result


def parse_lss(text):
    """Proof-of-concept messages: '24,1,3' or 'EVENT=24 ROUND=1 HEAT=3'.
    Real LSS output may require an adapter after packet capture.
    """
    txt=text.strip().strip('\x00')
    # Find keyed identifiers in any order. Allow Section or Heat synonyms.
    patterns = [r'\bEVENT\s*[:=]\s*(\d+)\b', r'\bROUND\s*[:=]\s*(\d+)\b', r'\b(?:HEAT|SECTION)\s*[:=]\s*(\d+)\b']
    vals=[re.search(p,txt,re.I) for p in patterns]
    if all(vals):
        return tuple(int(m.group(1)) for m in vals)
    if re.fullmatch(r'\s*\d+\s*[,;|]\s*\d+\s*[,;|]\s*\d+\s*',txt):
        return tuple(map(int,re.split(r'\s*[,;|]\s*',txt)))
    return None


class State:
    def __init__(self, path):
        self.path=Path(path).resolve()
        self.lock=threading.RLock()
        self.events={}
        self.selected=None
        self.manual=False
        self.loaded_at=None
        self.updated_at=time.time()
        self.error='Waiting for a readable EVT file'
        self.last_packet=''
        self.last_packet_at=None
        self.last_lss_key=None
        self.lss_status='No LSS messages received'
        self.lss_connected=False
        self.lss_remote=None
        self.lss_bytes=0
        self.lss_chunks=0
        self.raw_preview=''
        self.raw_hex=''
        self.raw_received_at=None
        self.raw_log_path=str(ROOT/'lss_raw.log')


    def next_section(self, current_key):
        """Return next EVT event/round/section in file order, not numerically incremented.
        EVT header order is the scheduled race order. Missing or last section has no successor.
        """
        keys=list(self.events)
        try:
            index=keys.index(current_key)
        except ValueError:
            return None
        return keys[index+1] if index+1<len(keys) else None

    def follow_current_lss(self):
        """Display the heat following the heat open in FinishLynx."""
        next_key=self.next_section(self.last_lss_key)
        self.selected=next_key
        if self.last_lss_key not in self.events:
            self.lss_status=f'Current LSS section {self.last_lss_key} not found in EVT'
        elif next_key is None:
            self.lss_status=f'No next section after FinishLynx {self.last_lss_key}'
        else:
            self.lss_status=f'FinishLynx {self.last_lss_key} → On Deck {next_key}'
        self.updated_at=time.time()

    def load(self, data):
        parsed=parse_evt(data)
        with self.lock:
            self.events=parsed
            if not self.manual and self.last_lss_key is not None:
                self.follow_current_lss()
            elif self.selected is None and self.last_lss_key is None:
                self.selected=next(iter(parsed))
            # In manual mode, preserve exact operator selection across EVT reloads.
            self.loaded_at=datetime.now().astimezone().isoformat(timespec='seconds')
            self.error=None
            self.updated_at=time.time()

    def set_section(self,key,manual):
        with self.lock:
            if key not in self.events:
                return False
            self.selected=key
            self.manual=manual
            self.updated_at=time.time()
            return True

    def on_raw(self, data, addr):
        stamp=datetime.now().astimezone().isoformat(timespec='seconds')
        preview=repr(data[:1000])
        hexdump=data[:1000].hex(' ')
        with self.lock:
            self.lss_bytes+=len(data)
            self.lss_chunks+=1
            self.raw_preview=preview
            self.raw_hex=hexdump
            self.raw_received_at=stamp
            self.lss_remote=str(addr)
            self.lss_status=f'Received {self.lss_bytes} raw bytes in {self.lss_chunks} chunk(s); checking format'
        try:
            with open(self.raw_log_path,'a',encoding='utf-8') as f:
                f.write(f'{stamp} FROM {addr} {len(data)} bytes: {preview}\n')
        except OSError as exc:
            print(f'RAW LOG WRITE ERROR: {exc}',flush=True)
        print(f'LSS RAW {stamp} from {addr} ({len(data)} bytes): {preview}',flush=True)

    def on_packet(self,text):
        key=parse_lss(text)
        with self.lock:
            self.last_packet=text[:300]
            self.last_packet_at=datetime.now().astimezone().isoformat(timespec='seconds')
            if key is None:
                self.lss_status='Unrecognized or diagnostic LSS packet'
                return
            self.last_lss_key=key
            if self.manual:
                self.lss_status=f'Received FinishLynx {key}; manual override active'
            else:
                self.follow_current_lss()

    def snapshot(self):
        with self.lock:
            keys=sorted(self.events)
            chosen=self.events.get(self.selected)
            return {'current':chosen,'selected':list(self.selected) if self.selected else None,
                    'sections':[{'key':list(k),'name':self.events[k]['name'],'section':k[2]} for k in keys],
                    'manual':self.manual,'finishlynx_key':list(self.last_lss_key) if self.last_lss_key else None,'loaded_at':self.loaded_at,'updated_at':self.updated_at,
                    'error':self.error,'evt_path':str(self.path), 'last_packet':self.last_packet,
                    'last_packet_at':self.last_packet_at,'lss_status':self.lss_status,
                    'lss_connected':self.lss_connected,'lss_remote':self.lss_remote,
                    'lss_bytes':self.lss_bytes,'lss_chunks':self.lss_chunks,
                    'raw_preview':self.raw_preview,'raw_hex':self.raw_hex,
                    'raw_received_at':self.raw_received_at,'raw_log_path':self.raw_log_path}


def file_watcher(st,stop):
    # Poll file content, debounce for 0.35 s, then require two equal reads to avoid partial writes.
    pending=None
    pending_since=0
    committed=None
    while not stop.is_set():
        try:
            data=st.path.read_bytes()
            fingerprint=hashlib.sha256(data).digest()
            if fingerprint != committed:
                if pending != fingerprint:
                    pending=fingerprint
                    pending_since=time.monotonic()
                elif time.monotonic()-pending_since >= .35:
                    data2=st.path.read_bytes()
                    if hashlib.sha256(data2).digest()==fingerprint:
                        try:
                            st.load(data2)
                            committed=fingerprint
                        except Exception as exc:
                            with st.lock: st.error=f'EVT reload delayed: {exc}'
            else:
                pending=None
        except OSError as exc:
            with st.lock: st.error=f'EVT currently unavailable: {exc}'
        stop.wait(.20)


def udp_listener(st,host,port,stop):
    sock=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
    try:
        sock.bind((host,port))
        sock.settimeout(.5)
        while not stop.is_set():
            try: payload,addr=sock.recvfrom(4096)
            except socket.timeout: continue
            except OSError: break
            st.on_packet(payload.decode('utf-8',errors='replace'))
    except OSError as exc:
        with st.lock: st.lss_status=f'UDP listener cannot bind {host}:{port}: {exc}'
    finally: sock.close()


def tcp_listener(st,host,port,stop):
    srv=socket.socket(socket.AF_INET,socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
    try:
        srv.bind((host,port));srv.listen(5);srv.settimeout(.5)
        print(f'TCP listener ready on {host}:{port}',flush=True)
        while not stop.is_set():
            try: conn,addr=srv.accept()
            except socket.timeout: continue
            print(f'LSS TCP CONNECTED: {addr}',flush=True)
            with st.lock:
                st.lss_connected=True
                st.lss_remote=str(addr)
                st.lss_status='TCP connected; waiting for first bytes' if not st.lss_chunks else st.lss_status
            with conn:
                conn.settimeout(1)
                buffer=b''
                while not stop.is_set():
                    try: data=conn.recv(4096)
                    except socket.timeout: continue
                    except OSError: break
                    if not data: break
                    st.on_raw(data,addr)  # Capture BEFORE framing or parsing
                    buffer+=data
                    if len(buffer)>16384: buffer=buffer[-8192:]
                    # Recognize CR, LF and CRLF, not only newline terminated messages.
                    while b'\n' in buffer or b'\r' in buffer:
                        indexes=[i for i in (buffer.find(b'\n'),buffer.find(b'\r')) if i>=0]
                        at=min(indexes)
                        line,buffer=buffer[:at],buffer[at+1:]
                        if line.strip(): st.on_packet(line.decode('utf-8',errors='replace'))
                    # If complete identifiers have arrived without terminator,
                    # parse them directly; leave raw capture intact for diagnosis.
                    if buffer and parse_lss(buffer.decode('utf-8',errors='replace')):
                        st.on_packet(buffer.decode('utf-8',errors='replace'))
                        buffer=b''
                if buffer.strip(): st.on_packet(buffer.decode('utf-8',errors='replace'))
            with st.lock:
                st.lss_connected=False
                st.lss_status='TCP disconnected' if not st.lss_chunks else st.lss_status
            print(f'LSS TCP DISCONNECTED: {addr}',flush=True)
    except OSError as exc:
        with st.lock: st.lss_status=f'TCP listener cannot bind {host}:{port}: {exc}'
    finally: srv.close()


def make_handler(st):
    class Handler(BaseHTTPRequestHandler):
        def send_data(self,body,status=200,ctype='application/json; charset=utf-8'):
            self.send_response(status)
            self.send_header('Content-Type',ctype)
            self.send_header('Cache-Control','no-store, max-age=0')
            self.send_header('Content-Length',str(len(body)))
            self.end_headers();self.wfile.write(body)
        def do_GET(self):
            p=urlparse(self.path).path
            if p in ('/','/control'):
                self.send_data((ROOT/'display.html').read_bytes(),200,'text/html; charset=utf-8')
            elif p=='/api/diagnostics':
                snap=st.snapshot()
                fields=['lss_connected','lss_remote','lss_bytes','lss_chunks','lss_status','raw_preview','raw_hex','raw_received_at','last_packet','last_packet_at','raw_log_path','evt_path']
                self.send_data(json.dumps({k:snap[k] for k in fields},indent=2).encode('utf-8'))
            elif p=='/api/state':
                self.send_data(json.dumps(st.snapshot()).encode('utf-8'))
            else:self.send_data(b'{"error":"not found"}',404)
        def do_POST(self):
            p=urlparse(self.path).path
            if p!='/api/select':return self.send_data(b'{"error":"not found"}',404)
            try:
                n=int(self.headers.get('Content-Length','0'))
                if n<1 or n>4096: raise ValueError('invalid request length')
                body=json.loads(self.rfile.read(n))
                if body.get('mode')=='auto':
                    with st.lock:
                        st.manual=False
                        if st.last_lss_key is not None:
                            st.follow_current_lss()
                        st.updated_at=time.time()
                    return self.send_data(b'{"ok":true}')
                if body.get('mode')!='manual':raise ValueError('invalid mode')
                key=tuple(int(v) for v in body['key'])
                if len(key)!=3 or not st.set_section(key,True):raise ValueError('unknown event key')
                self.send_data(b'{"ok":true}')
            except (ValueError,TypeError,KeyError,json.JSONDecodeError) as exc:
                self.send_data(json.dumps({'error':str(exc)}).encode(),400)
        def log_message(self,format,*args):
            if not self.path.startswith('/api/state'): super().log_message(format,*args)
    return Handler


def main():
    ap=argparse.ArgumentParser(description='Live On Deck FinishLynx EVT display')
    ap.add_argument('--evt',default=str(ROOT/'lynx.evt'),help='Path to the LIVE Lynx.evt file')
    ap.add_argument('--web-host',default='0.0.0.0')
    ap.add_argument('--web-port',type=int,default=8088)
    ap.add_argument('--lss-host',default='0.0.0.0')
    ap.add_argument('--lss-port',type=int,default=5213)
    ap.add_argument('--lss-protocol',choices=['udp','tcp','off'],default='udp')
    args=ap.parse_args()
    st=State(args.evt);stop=threading.Event()
    threading.Thread(target=file_watcher,args=(st,stop),daemon=True).start()
    if args.lss_protocol!='off':
        fn=udp_listener if args.lss_protocol=='udp' else tcp_listener
        threading.Thread(target=fn,args=(st,args.lss_host,args.lss_port,stop),daemon=True).start()
    server=ThreadingHTTPServer((args.web_host,args.web_port),make_handler(st))
    print(f'On Deck display: http://localhost:{args.web_port}/')
    print(f'EVT watched: {st.path}')
    print(f'LSS listener: {args.lss_protocol.upper()} {args.lss_host}:{args.lss_port}')
    print('Press Ctrl+C to stop.')
    try:server.serve_forever(poll_interval=.25)
    except KeyboardInterrupt:pass
    finally:stop.set();server.server_close()

if __name__=='__main__':main()
