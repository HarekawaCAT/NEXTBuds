$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

Write-Output "== icon =="
& ".\.venv\Scripts\python.exe" "scripts\make_icon.py"

Write-Output "== pyinstaller (onedir) =="
& ".\.venv\Scripts\python.exe" -m PyInstaller "app\nextbuds.spec" --noconfirm --clean --distpath "dist" --workpath "build"

Write-Output "== portable zip =="
& powershell -NoProfile -ExecutionPolicy Bypass -File "scripts\build_portable.ps1"

Write-Output "== installer =="
& powershell -NoProfile -ExecutionPolicy Bypass -File "scripts\build_installer.ps1"

Write-Output "== artifacts =="
Get-ChildItem "dist" -File | Select-Object Name, @{n='MB';e={[math]::Round($_.Length/1MB,1)}} | Format-Table -AutoSize
Get-ChildItem "dist\installer" -File -ErrorAction SilentlyContinue | Select-Object Name, @{n='MB';e={[math]::Round($_.Length/1MB,1)}} | Format-Table -AutoSize