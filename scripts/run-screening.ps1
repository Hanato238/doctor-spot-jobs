# ホスト（Windows）のタスクスケジューラから 1 日 2 回実行し、コンテナ内で spotjobs run を動かす。
# 出力はコンテナの /workspace/output（ホストからも見える）に、ログは state/logs/ に残す（30 日で消す）。
#
# タスクスケジューラへの登録例（PowerShell で 1 回だけ実行。時刻は好みで変える）:
#   $a = New-ScheduledTaskAction -Execute "powershell.exe" `
#          -Argument "-NoProfile -ExecutionPolicy Bypass -File `"<このファイルのフルパス>`""
#   $t = @((New-ScheduledTaskTrigger -Daily -At 7:00), (New-ScheduledTaskTrigger -Daily -At 19:00))
#   $s = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew `
#          -ExecutionTimeLimit (New-TimeSpan -Hours 2)
#   Register-ScheduledTask -TaskName "doctor-spot-jobs" -Action $a -Trigger $t -Settings $s
param([string]$Container = "doctor-spot-jobs")

$root = Split-Path -Parent $PSScriptRoot
$logDir = Join-Path $root "state\logs"
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
$log = Join-Path $logDir ("run-" + (Get-Date -Format "yyyyMMdd-HHmmss") + ".log")

# コンテナが止まっていれば起こす
$running = docker inspect -f "{{.State.Running}}" $Container 2>$null
if ($running -ne "true") {
    docker start $Container | Out-Null
    if ($LASTEXITCODE -ne 0) {
        "container $Container could not be started" | Out-File -FilePath $log -Encoding utf8
        exit 1
    }
}

# PowerShell 5.1 は外部コマンドの stderr をエラー扱いにするので、cmd でそのままファイルへ流す
cmd /c "docker exec -w /workspace $Container uv run python -m spotjobs run > `"$log`" 2>&1"
$code = $LASTEXITCODE

Get-ChildItem -Path $logDir -Filter "run-*.log" |
    Where-Object { $_.LastWriteTime -lt (Get-Date).AddDays(-30) } |
    Remove-Item -ErrorAction SilentlyContinue

exit $code
