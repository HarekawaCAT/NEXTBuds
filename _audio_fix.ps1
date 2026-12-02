$log = "E:\GitHub\NEXTBuds\_audio_fix.log"
Start-Transcript -Path $log -Force | Out-Null
[Console]::OutputEncoding = [Text.Encoding]::UTF8

function Show-Endpoints($tag) {
    Get-ChildItem "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\MMDevices\Audio\Render" | ForEach-Object {
        $p = Get-ItemProperty "$($_.PSPath)\Properties" -ErrorAction SilentlyContinue
        $n = $p.'{b3f8fa53-0004-438e-9003-51a46e139bfc},6'
        if ($n -match 'FreeBuds') {
            Write-Output ("{0}: {1} state={2}" -f $tag, $n, (Get-ItemProperty $_.PSPath).DeviceState)
        }
    }
}

Show-Endpoints "before"

$node = Get-PnpDevice -ErrorAction SilentlyContinue |
    Where-Object { $_.InstanceId -match '0000110B' -and $_.InstanceId -match '3066D0779C37' } |
    Select-Object -First 1

if ($node) {
    Write-Output ("restarting A2DP node: " + $node.InstanceId)
    Disable-PnpDevice -InstanceId $node.InstanceId -Confirm:$false -ErrorAction SilentlyContinue
    Start-Sleep -Seconds 3
    Enable-PnpDevice -InstanceId $node.InstanceId -Confirm:$false -ErrorAction SilentlyContinue
} else {
    Write-Output "A2DP node not found"
}

Write-Output "restarting audio services"
Restart-Service -Name BTAGService -Force -ErrorAction SilentlyContinue
Restart-Service -Name Audiosrv -Force -ErrorAction SilentlyContinue

Start-Sleep -Seconds 10
Show-Endpoints "after"

Stop-Transcript | Out-Null
