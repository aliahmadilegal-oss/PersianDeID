# Use a fresh Windows user or a disposable Windows VM. No elevation.
[CmdletBinding()]
param(
    [string]$Folder = (Join-Path $PSScriptRoot '..\dist\windows'),
    [switch]$CleanMachine,
    [switch]$ExportPdf
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
if (-not [Environment]::Is64BitProcess) { throw 'Use x64 PowerShell' }
$Folder = (Resolve-Path -LiteralPath $Folder).Path
$base = Join-Path $env:LOCALAPPDATA 'Programs\PersianDeID Studio'
$app = Join-Path $base 'current'
$key = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\PersianDeIDStudio'
$desktop = Join-Path ([Environment]::GetFolderPath('DesktopDirectory')) 'PersianDeID Studio.lnk'
$menu = Join-Path ([Environment]::GetFolderPath('Programs')) 'PersianDeID Studio.lnk'
$setup = Join-Path $Folder 'PersianDeID-Studio-Setup-x64.exe'
$zip = Join-Path $Folder 'PersianDeID-Studio-Portable-x64.zip'
function Confirm-StudioFiles([string]$Directory, [string]$Manifest) {
    $entries = Get-Content -LiteralPath (Join-Path $Directory $Manifest) -Encoding UTF8
    if (-not $entries) { throw 'Empty file inventory' }
    foreach ($line in $entries) {
        if ($line -notmatch '^([a-f0-9]{64})  ([a-z0-9 ._/-]+)$') { throw 'Invalid inventory' }
        $relative = $Matches[2]
        $expected = $Matches[1]
        if ($relative.Contains('..') -or $relative.StartsWith('/')) { throw 'Invalid path' }
        $file = Join-Path $Directory $relative
        if ((Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -ne $expected) {
            throw "Hash mismatch for $relative"
        }
    }
    Write-Output "Verified $($entries.Count) entries in $Manifest"
}
function Invoke-StudioCheck([string]$File, [string]$Arg) {
    $proc = Start-Process -FilePath $File -ArgumentList $Arg -Wait -PassThru
    if ($proc.ExitCode -ne 0) { throw "Process failed with code $($proc.ExitCode)" }
}
Confirm-StudioFiles $Folder 'SHA256SUMS.txt'
if (-not $CleanMachine) {
    Write-Output 'Checksums only. Pass -CleanMachine on a fresh test system to install, reinstall and remove.'
    return
}
foreach ($item in @($base, $desktop, $menu, $key)) {
    if (Test-Path -LiteralPath $item) { throw 'Existing installation or shortcut. Use a fresh user.' }
}
$work = Join-Path $env:TEMP ('Studio-' + [char]0x641 + [char]0x627 + ' ' + [guid]::NewGuid())
New-Item -ItemType Directory -Path $work | Out-Null
try {
    Expand-Archive -LiteralPath $zip -DestinationPath $work
    $portable = Join-Path $work 'PersianDeID Studio'
    Confirm-StudioFiles $portable 'MANIFEST.sha256'
    Invoke-StudioCheck (Join-Path $portable 'PersianDeID Studio.exe') '--self-test'
    foreach ($round in 1, 2) {
        Invoke-StudioCheck $setup '/S'
        Confirm-StudioFiles $app 'MANIFEST.sha256'
        foreach ($link in @($desktop, $menu)) {
            if (-not (Test-Path -LiteralPath $link -PathType Leaf)) { throw 'Missing shortcut' }
        }
        if ((Get-ItemProperty -LiteralPath $key).DisplayVersion -ne '0.11.0rc5') {
            throw 'Unexpected registration'
        }
        Invoke-StudioCheck (Join-Path $app 'PersianDeID Studio.exe') '--self-test'
        Write-Output "Install pass $round OK"
    }
    if ($ExportPdf) {
        & (Join-Path $app 'runtime\python.exe') -I -B -X utf8 -m persiandeid.studio.smoke --export-pdf
        if ($LASTEXITCODE -ne 0) { throw 'Synthetic PDF export failed' }
    }
    $probe = Join-Path $app ('unowned-' + [guid]::NewGuid() + '.txt')
    Set-Content -LiteralPath $probe -Value 'preserve'
    Invoke-StudioCheck (Join-Path $app 'Uninstall.exe') '/S'
    foreach ($item in @($desktop, $menu, $key, (Join-Path $app 'PersianDeID Studio.exe'),
            (Join-Path $app 'runtime\pythonw.exe'), (Join-Path $app 'Uninstall.exe'))) {
        if (Test-Path -LiteralPath $item) { throw 'Uninstall left a component' }
    }
    if ((Get-Content -LiteralPath $probe) -ne 'preserve') { throw 'Unrelated file changed' }
    Remove-Item -LiteralPath $probe
    foreach ($dir in @($app, $base)) {
        if (Test-Path -LiteralPath $dir) { [IO.Directory]::Delete($dir, $false) }
    }
    Write-Output 'PASS portable, install, reinstall, shortcuts, registry, self-test and uninstall'
} finally {
    Remove-Item -LiteralPath $work -Recurse -Force
}
