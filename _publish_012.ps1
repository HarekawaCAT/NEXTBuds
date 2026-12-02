$ErrorActionPreference = "Continue"
Set-Location "E:\GitHub\NEXTBuds"

function Wait-Proxy {
    for ($i = 0; $i -lt 60; $i++) {
        if (Test-NetConnection -ComputerName 127.0.0.1 -Port 7897 -InformationLevel Quiet -WarningAction SilentlyContinue) { return $true }
        Start-Sleep -Seconds 10
    }
    return $false
}

if (-not (Wait-Proxy)) { Write-Output "PROXY_TIMEOUT"; exit 1 }
Write-Output "proxy up"

git push origin refs/tags/v0.1.5:refs/tags/v0.1.5 2>&1 | Select-Object -Last 1
$tags = git ls-remote --tags origin 2>&1 | Select-String "v0.1.5"
if (-not $tags) { Write-Output "TAG_PUSH_FAILED" } else { Write-Output "tag pushed" }

$cred = "protocol=https`nhost=github.com`n`n" | git credential fill 2>$null
$token = ($cred | Select-String '^password=').Line -replace '^password=',''
$h = @{ Authorization = "Bearer $token"; "User-Agent" = "NEXTBuds-release"; Accept = "application/vnd.github+json" }

$payload = Get-Content "_release_body.json" -Raw -Encoding UTF8
$rel = $null
for ($i = 0; $i -lt 5 -and -not $rel; $i++) {
    try {
        $rel = Invoke-RestMethod -Method Post -Uri "https://api.github.com/repos/HarekawaCAT/NEXTBuds/releases" -Headers $h -Body ([Text.Encoding]::UTF8.GetBytes($payload)) -ContentType "application/json; charset=utf-8" -Proxy "http://127.0.0.1:7897" -TimeoutSec 60
    } catch {
        if ($_.ErrorDetails.Message -match "already_exists") {
            $rel = Invoke-RestMethod -Uri "https://api.github.com/repos/HarekawaCAT/NEXTBuds/releases/tags/v0.1.5" -Headers $h -Proxy "http://127.0.0.1:7897" -TimeoutSec 60
        } else { Start-Sleep -Seconds 8 }
    }
}
if (-not $rel) { Write-Output "RELEASE_FAILED"; exit 1 }
Write-Output ("release id=" + $rel.id)

$files = @(
    @{ path = "dist\NEXTBuds-0.1.5-portable-win64.zip"; type = "application/zip" },
    @{ path = "dist\installer\NEXTBuds-0.1.5-setup.exe"; type = "application/octet-stream" }
)
foreach ($f in $files) {
    $name = Split-Path $f.path -Leaf
    $ok = $false
    for ($i = 1; $i -le 5 -and -not $ok; $i++) {
        $out = & curl.exe -s -S -X POST -H "Authorization: Bearer $token" -H "Content-Type: $($f.type)" -H "User-Agent: NEXTBuds-release" --data-binary "@$($f.path)" -x http://127.0.0.1:7897 --retry 2 --max-time 1800 "https://uploads.github.com/repos/HarekawaCAT/NEXTBuds/releases/$($rel.id)/assets?name=$name" 2>&1
        if ($out -match '"state"') { $ok = $true; Write-Output ("uploaded " + $name + " (attempt " + $i + ")") }
        else { Start-Sleep -Seconds 10 }
    }
    if (-not $ok) { Write-Output ("UPLOAD_FAILED " + $name) }
}

$final = Invoke-RestMethod -Uri "https://api.github.com/repos/HarekawaCAT/NEXTBuds/releases/tags/v0.1.5" -Headers $h -Proxy "http://127.0.0.1:7897" -TimeoutSec 60
Write-Output ("assets: " + (($final.assets | ForEach-Object { $_.name + "=" + [math]::Round($_.size/1MB,1) + "MB" }) -join ", "))
Write-Output "DONE"
