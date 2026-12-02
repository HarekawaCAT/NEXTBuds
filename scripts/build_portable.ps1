$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

$version = "0.1.0"
$src = "dist\NEXTBuds"
$outDir = "dist\NEXTBuds-$version-portable-win64"

if (-not (Test-Path $src)) { throw "run pyinstaller first" }
if (Test-Path $outDir) { Remove-Item $outDir -Recurse -Force }
Copy-Item $src $outDir -Recurse
New-Item (Join-Path $outDir "portable.marker") -ItemType File | Out-Null

$note = @"
NEXTBuds portable v$version

Unzip and run NEXTBuds.exe. No installation required.
Data is stored in the data\ folder next to the exe.

NEXTBuds 便携版 v$version
解压后双击 NEXTBuds.exe 即可运行，无需安装。
配置与缓存保存在 data\ 目录（与 exe 同级），删除整个文件夹即完全卸载。
"@
$note | Set-Content (Join-Path $outDir "README.txt") -Encoding UTF8

$zip = "dist\NEXTBuds-$version-portable-win64.zip"
if (Test-Path $zip) { Remove-Item $zip -Force }
Compress-Archive -Path "$outDir\*" -DestinationPath $zip -Force
Write-Output ("portable: {0} ({1:N1} MB)" -f $zip, ((Get-Item $zip).Length / 1MB))