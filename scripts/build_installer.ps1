$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

$version = "0.1.5"
$iscc = @(
    "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe",
    "C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
    "C:\Program Files\Inno Setup 6\ISCC.exe"
) | Where-Object { Test-Path $_ } | Select-Object -First 1

if (-not $iscc) { throw "Inno Setup not found" }
Write-Output "iscc: $iscc"
& $iscc "scripts\installer.iss"
Write-Output "iscc exit: $LASTEXITCODE"

$setup = "dist\installer\NEXTBuds-$version-setup.exe"
if (Test-Path $setup) {
    Write-Output ("installer: {0} ({1:N1} MB)" -f $setup, ((Get-Item $setup).Length / 1MB))
} else {
    throw "installer not generated"
}