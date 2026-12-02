$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

Write-Output "== 生成图标 =="
& ".\.venv\Scripts\python.exe" "scripts\make_icon.py"

Write-Output "== PyInstaller 打包 =="
& ".\.venv\Scripts\python.exe" -m PyInstaller "app\nextbuds.spec" --noconfirm --clean --distpath "dist" --workpath "build"

Write-Output "== 产物 =="
Get-ChildItem "dist\NEXTBuds" -ErrorAction SilentlyContinue | Select-Object Name, Length | Format-Table -AutoSize
