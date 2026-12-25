# ============================================================================
#  Client Translator - create Desktop + Start-menu shortcuts (one-time setup).
#
#  Run once:
#      powershell -ExecutionPolicy Bypass -File tools\install-shortcuts.ps1
#
#  Creates two shortcuts that launch the silent VBScript launchers, so you can
#  open/stop the app from an icon with no terminal.
#
#  Optionally pass -LiveUrl to also drop a "Client Translator (Live)" web
#  shortcut once the app is deployed:
#      ... -File tools\install-shortcuts.ps1 -LiveUrl https://your-app.vercel.app
# ============================================================================

param(
    [string]$LiveUrl = ""
)

$ErrorActionPreference = 'Stop'

# tools\ -> repo root
$root = Split-Path -Parent $PSScriptRoot

$ws       = New-Object -ComObject WScript.Shell
$desktop  = $ws.SpecialFolders('Desktop')    # resolves OneDrive-redirected Desktop
$programs = $ws.SpecialFolders('Programs')    # Start-menu Programs folder

$wscript = Join-Path $env:WINDIR 'System32\wscript.exe'
$launch  = Join-Path $root 'launch.vbs'
$stop    = Join-Path $root 'stop.vbs'
$icon    = Join-Path $root 'tools\app.ico'

function New-AppShortcut($linkPath, $vbsPath, $description) {
    $sc = $ws.CreateShortcut($linkPath)
    $sc.TargetPath       = $wscript
    $sc.Arguments        = '"' + $vbsPath + '"'
    $sc.WorkingDirectory = $root
    $sc.Description       = $description
    if (Test-Path $icon) { $sc.IconLocation = $icon }
    $sc.Save()
    Write-Host "  created: $linkPath"
}

foreach ($dir in @($desktop, $programs)) {
    New-AppShortcut (Join-Path $dir 'Client Translator.lnk')      $launch 'Start Client Translator and open it in your browser'
    New-AppShortcut (Join-Path $dir 'Stop Client Translator.lnk') $stop   'Stop the Client Translator servers'
}

if ($LiveUrl -ne "") {
    $urlPath = Join-Path $desktop 'Client Translator (Live).url'
    "[InternetShortcut]`r`nURL=$LiveUrl" | Set-Content -Path $urlPath -Encoding ASCII
    Write-Host "  created: $urlPath -> $LiveUrl"
}

Write-Host ""
Write-Host "Done. Look for 'Client Translator' on your Desktop and in the Start menu."
