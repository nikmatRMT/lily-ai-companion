$env:HERMES_HOME = "d:\4.1\hermes agent"
$env:PYTHONIOENCODING = "utf-8"
$env:HERMES_DISABLE_LAZY_INSTALLS = "true"
$env:PYTHONPATH = "d:\4.1\hermes agent\hermes-agent"
Set-Location "d:\4.1\hermes agent"
$Host.UI.RawUI.WindowTitle = "Lily / Hermes Diagnostics"
$HERMES_PY = "d:\4.1\hermes agent\installs\63101e72611a5de5\environments\b04673c67a114d1aa7fd5fdaf48398e0\venv\Scripts\python.exe"

function cek-log {
    Get-Content "d:\4.1\hermes agent\logs\errors.log" -Tail 30
}

function cek-alert {
    Get-Content "d:\4.1\hermes agent\logs\lily_alerts.log" -Tail 30
}

function cek-status {
    & $HERMES_PY -m hermes_cli.main gateway status
    & $HERMES_PY -m hermes_cli.main cron status
}

function restart-lily {
    & $HERMES_PY -m hermes_cli.main gateway restart
}

Clear-Host
Write-Host "==========================================================" -ForegroundColor Yellow
Write-Host "   LILY / HERMES DIAGNOSTIC TERMINAL" -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Yellow
Write-Host ""

$lastAlertPath = "d:\4.1\hermes agent\logs\last_alert.txt"
if (Test-Path $lastAlertPath) {
    Get-Content $lastAlertPath -Encoding UTF8
} else {
    Write-Host "Belum ada alert terbaru." -ForegroundColor Gray
}

Write-Host ""
Write-Host "Perintah navigasi cepat:" -ForegroundColor Green
Write-Host "  cek-log      -> lihat 30 baris terakhir logs/errors.log"
Write-Host "  cek-alert    -> lihat riwayat logs/lily_alerts.log"
Write-Host "  cek-status   -> cek status gateway & jadwal cron"
Write-Host "  restart-lily -> restart Hermes gateway"
Write-Host ""
