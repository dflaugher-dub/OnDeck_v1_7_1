# Invoked by Start_OnDeck.bat; wait until the OnDeck server responds.
$ErrorActionPreference = 'SilentlyContinue'
$uri = 'http://127.0.0.1:8088/api/state'
$ready = $false
for ($i = 0; $i -lt 100; $i++) {
  try {
    $r = Invoke-WebRequest -Uri $uri -UseBasicParsing -TimeoutSec 1
    if ($r.StatusCode -eq 200) { $ready = $true; break }
  } catch {}
  Start-Sleep -Milliseconds 250
}
if ($ready) {
  # Open the full operator control interface in a separate normal browser tab.
  Start-Process 'http://127.0.0.1:8088/control'
  # Open the independent positioned display-only window using saved coordinates.
  & (Join-Path $PSScriptRoot 'Open_Display_600px.ps1') -NoPrompt
} else {
  Write-Output 'OnDeck web server did not become ready; neither browser view was opened.'
}
