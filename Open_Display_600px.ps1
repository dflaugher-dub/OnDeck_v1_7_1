param([switch]$NoPrompt)
# OnDeck Display Placement dialog (Windows PowerShell 5.1 or PowerShell 7 on Windows)
# Opens the existing OnDeck display in a standalone browser window.
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
[System.Windows.Forms.Application]::EnableVisualStyles()

$configPath = Join-Path $PSScriptRoot 'display_position.json'
$defaults = @{ X = 1320; Y = 0; Width = 600; Height = 900 }
$settings = $defaults.Clone()
if (Test-Path -LiteralPath $configPath) {
  try {
    $saved = Get-Content -LiteralPath $configPath -Raw | ConvertFrom-Json
    foreach ($field in @('X', 'Y', 'Width', 'Height')) {
      if ($null -ne $saved.$field) { $settings[$field] = [int]$saved.$field }
    }
  } catch {
    [System.Windows.Forms.MessageBox]::Show('Saved placement settings were invalid. Defaults will be used.', 'OnDeck', 'OK', 'Warning') | Out-Null
  }
}

$form = New-Object System.Windows.Forms.Form
$form.Text = 'OnDeck - Display Placement'
$form.ClientSize = New-Object System.Drawing.Size(335, 255)
$form.FormBorderStyle = 'FixedDialog'
$form.MaximizeBox = $false
$form.MinimizeBox = $false
$form.StartPosition = 'CenterScreen'
$form.Font = New-Object System.Drawing.Font('Segoe UI', 10)

$intro = New-Object System.Windows.Forms.Label
$intro.Text = 'Set the display window position (screen pixels):'
$intro.Location = New-Object System.Drawing.Point(16, 15)
$intro.AutoSize = $true
$form.Controls.Add($intro)

$controls = @{}
foreach ($item in @(
  @{ Name='X'; Label='X position'; X=16; Y=53 },
  @{ Name='Y'; Label='Y position'; X=170; Y=53 },
  @{ Name='Width'; Label='Width'; X=16; Y=119 },
  @{ Name='Height'; Label='Height'; X=170; Y=119 }
)) {
  $label = New-Object System.Windows.Forms.Label
  $label.Text = $item.Label
  $label.Location = New-Object System.Drawing.Point($item.X, $item.Y)
  $label.AutoSize = $true
  $form.Controls.Add($label)

  $inputBox = New-Object System.Windows.Forms.TextBox
  $inputBox.Location = New-Object System.Drawing.Point($item.X, ($item.Y + 23))
  $inputBox.Size = New-Object System.Drawing.Size(135, 27)
  $inputBox.Text = [string]$settings[$item.Name]
  $form.Controls.Add($inputBox)
  $controls[$item.Name] = $inputBox
}

$open = New-Object System.Windows.Forms.Button
$open.Text = 'Save && Open Display'
$open.Location = New-Object System.Drawing.Point(16, 197)
$open.Size = New-Object System.Drawing.Size(192, 36)
$form.Controls.Add($open)
$form.AcceptButton = $open

$cancel = New-Object System.Windows.Forms.Button
$cancel.Text = 'Cancel'
$cancel.Location = New-Object System.Drawing.Point(219, 197)
$cancel.Size = New-Object System.Drawing.Size(100, 36)
$cancel.Add_Click({ $form.DialogResult = [System.Windows.Forms.DialogResult]::Cancel; $form.Close() })
$form.Controls.Add($cancel)
$form.CancelButton = $cancel

$open.Add_Click({
  $values = @{}
  foreach ($field in @('X','Y','Width','Height')) {
    $number = 0
    if (-not [int]::TryParse($controls[$field].Text.Trim(), [ref]$number)) {
      [System.Windows.Forms.MessageBox]::Show("$field must be a whole number.", 'Invalid position', 'OK', 'Warning') | Out-Null
      $controls[$field].Focus()
      return
    }
    $values[$field] = $number
  }
  if ($values.Width -lt 300 -or $values.Height -lt 250) {
    [System.Windows.Forms.MessageBox]::Show('Width must be at least 300 and height at least 250 pixels.', 'Invalid window size', 'OK', 'Warning') | Out-Null
    return
  }
  try {
    $values | ConvertTo-Json | Set-Content -LiteralPath $configPath -Encoding UTF8
  } catch {
    [System.Windows.Forms.MessageBox]::Show("Cannot save the display location:`n$($_.Exception.Message)", 'OnDeck', 'OK', 'Error') | Out-Null
    return
  }
  $form.Tag = $values
  $form.DialogResult = [System.Windows.Forms.DialogResult]::OK
  $form.Close()
})

if ($NoPrompt) {
  # Use saved settings without opening the placement editor.
  $rect = $settings
} else {
  $result = $form.ShowDialog()
  if ($result -ne [System.Windows.Forms.DialogResult]::OK) { exit 0 }
  $rect = $form.Tag
}
$X = [int]$rect.X
$Y = [int]$rect.Y
$Width = [int]$rect.Width
$Height = [int]$rect.Height
$Url = 'http://localhost:8088/?display=1'

$edgeCandidates = @(
  "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe",
  "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe"
)
$chromeCandidates = @(
  "$env:ProgramFiles\Google\Chrome\Application\chrome.exe",
  "${env:ProgramFiles(x86)}\Google\Chrome\Application\chrome.exe"
)
$browser = @($edgeCandidates + $chromeCandidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1)
if ($browser.Count -eq 0) {
  [System.Windows.Forms.MessageBox]::Show('Microsoft Edge or Google Chrome was not found.', 'OnDeck', 'OK', 'Error') | Out-Null
  exit 1
}

Add-Type @'
using System;
using System.Runtime.InteropServices;
public static class OnDeckWindow {
  [DllImport("user32.dll", CharSet=CharSet.Unicode)]
  public static extern IntPtr FindWindow(string className, string windowName);
  [DllImport("user32.dll", SetLastError=true)]
  [return: MarshalAs(UnmanagedType.Bool)]
  public static extern bool MoveWindow(IntPtr windowHandle, int x, int y, int width, int height, bool repaint);
}
'@

try {
  Start-Process -FilePath $browser[0] -ArgumentList @("--app=$Url", "--window-position=$X,$Y", "--window-size=$Width,$Height")
  # The browser uses an existing process in some installations. Locate its app window by title.
  $hwnd = [IntPtr]::Zero
  for ($i = 0; $i -lt 60 -and $hwnd -eq [IntPtr]::Zero; $i++) {
    Start-Sleep -Milliseconds 250
    $hwnd = [OnDeckWindow]::FindWindow($null, 'On Deck Display 600')
  }
  if ($hwnd -ne [IntPtr]::Zero) {
    if (-not [OnDeckWindow]::MoveWindow($hwnd, $X, $Y, $Width, $Height, $true)) {
      [System.Windows.Forms.MessageBox]::Show('Browser opened, but Windows did not allow automatic positioning.', 'OnDeck', 'OK', 'Warning') | Out-Null
    }
  } else {
    [System.Windows.Forms.MessageBox]::Show('Browser opened, but its display window could not be identified for exact placement. Check the location.', 'OnDeck', 'OK', 'Warning') | Out-Null
  }
} catch {
  [System.Windows.Forms.MessageBox]::Show("Could not open the display:`n$($_.Exception.Message)", 'OnDeck', 'OK', 'Error') | Out-Null
  exit 1
}
