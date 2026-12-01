OnDeck v1.7 — NEXT heat display

When FinishLynx sends event/round/section, OnDeck displays the following section in the order its headers appear in the live lynx.evt.
Example: FL Event 24 Section 3 -> OnDeck Section 4. Last section of Event 24 -> first section of the next event in EVT. If FL is on final heat in file, OnDeck shows End of scheduled events, rather than showing an incorrect heat.

This version uses the EXACT current EVT header order rather than assuming heat numbers are consecutive. It recalculates the next heat on every successful EVT reload, handling late additions and reseeding. Manual selection still shows precisely the selected heat, and Follow LSS resumes next-heat behavior.

IMPORTANT: CLOSE the old OnDeck program before running v1.7. Leave the working OnDeck_Diagnostic.lss in FinishLynx unchanged.

Edit EVT_FILE near top of Start_OnDeck.bat if your path differs. The supplied default is C:\DCT Meets\Current\lynx.evt.

Windows user-specific placement settings: copy display_position.json from prior folder to this new folder if you have customized X/Y.

TCP 5213 receives LSS; HTTP 8088 serves the screen. Six athletes per page, six seconds per page.

Note: At present, the initial display before any LSS packet will show the first section. Automatic FOLLOW selects next only once the first valid LSS key arrives.
