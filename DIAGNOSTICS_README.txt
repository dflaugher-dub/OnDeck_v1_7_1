OnDeck v1.6 - raw LSS diagnostics
================================

WHY: A TCP connection was confirmed by netstat, but OnDeck said no LSS
messages received. In v1.5 the TCP listener waited for a newline before
reporting a message. v1.6 captures every incoming read immediately.

1. Completely stop the old OnDeck process (Ctrl+C in its console). Do not
   run both versions on TCP 5213 / HTTP 8088 at once.
2. Launch Start_OnDeck.bat in this folder.
3. Advance FinishLynx to a new heat. Try an explicit scoreboard refresh.
4. In a browser open http://localhost:8088/api/diagnostics
5. Check lss_connected, lss_bytes, raw_preview, raw_hex.
6. You can also inspect lss_raw.log created beside ondeck.py.

INTERPRETATION
- TCP connected, lss_bytes=0: FinishLynx opened a socket but sent no bytes.
  Look at scoreboard triggering and LSS script sections; not a parser issue.
- lss_bytes > 0, last_packet absent: bytes arrived without line termination,
  or the payload is not recognized by the parser. Share raw_preview/hex.
- lss_bytes > 0, last_packet populated, no screen change: compare the
  identifiers with your live EVT and whether manual override is active.

SECURITY: raw LSS payloads and logs may include meet information; diagnostic
endpoint is on the local network if the web server listens on 0.0.0.0.

IMPORTANT: OnDeck.lss is the existing experimental scoreboard script, not
validated against your specific FinishLynx installation. This update only
changes receiver diagnostics and framing, not the LSS format.
