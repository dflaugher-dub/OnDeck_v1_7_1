PREMIER RESULTS — ON DECK v1 (prototype)
=======================================

WHAT WORKS
- Reads the supplied FinishLynx/AthleticRUNMEET lynx.evt file structure.
- Displays event, section of total, lane, bib, first initial / last name, team.
- Checks the LIVE EVT file 5 times per second, waits for writes to settle, and keeps the last successfully parsed data.
- Automatically incorporates revised lane assignments, entries, new events, and new sections.
- Includes browser-based manual section selection, Previous / Next, and Follow LSS.
- Receives test network identifiers through UDP or newline-delimited TCP.
- Serves the screen and control panel over the local network.
- Uses ONLY Python's standard library. No packages to install.

QUICK START (WINDOWS)
1. Install Python 3.10+ if it is not already installed.
2. Double-click Start_OnDeck.bat (uses sample_lynx.evt until you copy a live lynx.evt alongside it).
3. On the same computer, open http://localhost:8088/control
4. Open http://localhost:8088/?display=1 for a clean screen without controls.
5. To monitor a REAL EVT elsewhere, edit EVT_FILE in Start_OnDeck.bat or run:
     py -3 ondeck.py --evt "C:\YourMeetFolder\lynx.evt"
6. On another timing-network computer, open http://TIMING-COMPUTER-IP:8088/?display=1
   If needed, allow inbound TCP 8088 through Windows Firewall on a trusted private network.

FINISHLYNX / LSS — NOT YET VERIFIED
Version 1.2 runs a TCP listener on port 5213 by default, matching the included OnDeck.lss
start-list-header script. This exact script still requires confirmation on your FinishLynx PC.

Recognized inbound packets (examples):
    24,1,3
    24;1;3
    EVENT=24 ROUND=1 HEAT=3
    EVENT:24 ROUND:1 SECTION:3
Event, round, and section are required, and the three fields must match the EVT header.
Other proprietary scoreboard message formats require an adapter after capture of a real packet.

Send a packet using PowerShell from another computer (or same computer):
    $u = New-Object System.Net.Sockets.UdpClient
    $b = [Text.Encoding]::UTF8.GetBytes('24,1,3')
    [void]$u.Send($b,$b.Length,'127.0.0.1',5213)
    $u.Close()

Optional listener flags:
  --lss-protocol udp    default
  --lss-protocol tcp    expects newline-separated messages
  --lss-protocol off    manual-only mode
  --lss-port 5213       configurable; avoid conflicts with existing live scoreboards
  --web-port 8088       configurable

OPERATOR NOTES
- The current event/section advances with the latest recognized LSS key in FOLLOW mode.
- If you select a section manually, new network packets are still received but do not change the
  displayed section until you click Follow LSS.
- If the active section disappears from a newer EVT revision, display reports the missing section
  rather than silently jumping to a different race.
- If an EVT write cannot be parsed, the last good data remain on screen.
- The first valid EVT section is shown at startup until an LSS message is received.
- This prototype is not authenticated. Run only on your trusted timing LAN; do not port-forward it.
- The purple Pr mark is a simple placeholder, NOT your actual Premier Results logo.

FURTHER WORK / LIMITATIONS
- Verify the actual LSS event-change payload by capturing one or more real packets.
- Adapt the listener to the exact FinishLynx scoreboard message format (and transport) observed.
- Testing needed against a real actively rewritten live EVT file; this sample has a single event.
- The parser expects event headers beginning with three numeric fields and athlete records
  beginning with an empty field followed by bib, lane, last, first, team.
- A syntactically valid but incomplete file may still pass validation during a long overwrite;
  preserve latest file until stable and consider atomic writes where supported.
- This is a development prototype, not a Windows EXE / installer.
- Replace the placeholder mark with the real logo, and size the display after choosing hardware.


600-PIXEL DISPLAY WINDOW (v1.1)
--------------------------------
1. Start the server using Start_OnDeck.bat as usual.
2. Double-click Open_Display_600px.bat.
3. The display-only view opens in its own Microsoft Edge (or Chrome)
   app window at X=1320, Y=0, with outer width=600 and height=900 pixels.
4. The display page uses compact typography and layout suitable for 600px width.
5. The operator control page is unchanged.

To change height or location, edit $Height, $X or $Y at the top of
Open_Display_600px.ps1. The width is set by $Width = 600.

Windows may limit window geometry if the target coordinates are off-screen
or the browser enforces a minimum size. The PowerShell script attempts to
set the exact outer window bounds after launching it. The browser content
area can be slightly narrower than 600 due to window decorations.
This uses only Windows PowerShell and installed Edge/Chrome (no new Python dependencies).


ONDECK 1.2 — FINISHLYNX NETWORK INTEGRATION
-----------------------------------------
OnDeck.lss is for the FINISHLYNX PC, not the display PC. Copy it into the
FinishLynx installation directory (typically C:\Lynx). Restart FinishLynx.
In Scoreboard > Options, add a dedicated scoreboard:
  Script: OnDeck.lss
  Serial Port: Network (connect)
  IP Address: LAN IPv4 address of the ONDECK/DISPLAY PC (NOT 127.0.0.1)
  Port: 5213 (TCP)
  Running Time: Off
  Results: Auto
  Paging: Off
Restart FinishLynx again after changing scoreboard settings.

On the OnDeck PC, run Start_OnDeck.bat (now defaults to TCP 5213).
Allow inbound TCP 5213 and 8088 in Windows Firewall on the private LAN.
Make sure both computers access the SAME live lynx.evt: copy it into the
OnDeck directory only for testing; for races, use a reliably shared path
and set EVT_FILE in Start_OnDeck.bat to the UNC path.

The LSS sends EVENT=24 ROUND=1 HEAT=3 when a start-list header or started
header is emitted. FinishLynx behavior when simply switching/opening a
heat (without a results refresh) must be verified on your installed version.
If the current section does not follow, check the control page LSS status
and packet capture; do not assume this script has been live-validated.

TCP test from another Windows computer using PowerShell:
  $c = New-Object Net.Sockets.TcpClient('ONDECK_IP', 5213)
  $s = $c.GetStream()
  $b = [Text.Encoding]::ASCII.GetBytes("EVENT=24 ROUND=1 HEAT=3`r`n")
  $s.Write($b,0,$b.Length); $c.Close()

Important: if you previously used the v1.1 UDP launcher, replace it with
this updated TCP launcher. UDP packets will not reach the TCP listener.

DISPLAY PLACEMENT GUI (v1.3)
----------------------------
1. Start the OnDeck Python server with Start_OnDeck.bat.
2. Double-click Open_Display_600px.bat.
3. Enter X and Y (defaults: 1320 and 0). Width defaults to 600 px;
   height defaults to 900 px. Width and height can also be adjusted.
4. Click "Save & Open Display". These settings are saved in
   display_position.json and restored next time.
5. The display is a separate Edge/Chrome app window. The OnDeck
   browser control panel and FinishLynx TCP listener are unchanged.

Coordinates follow the Windows virtual desktop. Negative X/Y values are
allowed for secondary monitors located left of/above the primary monitor.
If Windows display scaling is greater than 100%, positions and window sizes
may use logical rather than physical screen pixels; verify the placement.
The OnDeck server must already be running on localhost:8088.

ONDECK v1.4 — PERSISTENT DISPLAY PLACEMENT ON MAIN STARTUP
--------------------------------------------------------
The main Start_OnDeck.bat now automatically opens the display-only Edge/Chrome
window once its local web server is ready. It reads display_position.json,
previously saved by the placement GUI. The main control page also opens.

To change X, Y, Width or Height, run Open_Display_600px.bat and click
Save & Open Display. Future runs of Start_OnDeck.bat reuse the saved values
without asking for them again. The saved settings and launched display are
independent of the browser-based operator control page.

IMPORTANT WHEN UPGRADING: If you previously saved coordinates in an older
OnDeck folder, copy display_position.json into this new folder. Otherwise
initial defaults are X=1320, Y=0, Width=600, Height=900.

Do not run two OnDeck server instances at the same time on port 8088.
If the server cannot start, close any previous OnDeck server and try again.


ONDECK v1.5 - AUTOMATIC PAGING
--------------------------------
The On Deck browser display shows up to six athletes per page. If a
section contains seven or more athletes, pages rotate automatically
every SIX (6) seconds and loop to the first page after the last.
A Page X of Y label appears only when more than one page is needed.
Advancing the current event/section, or changing the current roster
in lynx.evt, resets paging to Page 1. Normal half-second status
polls do not reset the page timer. X/Y placement and network ports
remain unchanged from v1.4.
