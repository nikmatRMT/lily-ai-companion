@echo off
rem Hermes Agent Gateway - Messaging Platform Integration
cd /d "d:\4.1\hermes agent"
set "HERMES_HOME=d:\4.1\hermes agent"
set "PYTHONIOENCODING=utf-8"
set "HERMES_GATEWAY_DETACHED=1"
set "VIRTUAL_ENV=d:\4.1\hermes agent\installs\63101e72611a5de5\environments\b04673c67a114d1aa7fd5fdaf48398e0\venv"
set "PYTHONPATH=d:\4.1\hermes agent\hermes-agent;%PYTHONPATH%"
set "HERMES_DISABLE_LAZY_INSTALLS=true"
set "HERMES_TELEGRAM_TEXT_BATCH_DELAY_SECONDS=2.2"
set "HERMES_GATEWAY_BUSY_ACK_ENABLED=false"
set "HERMES_SILENT_SYSTEM_NOTICES=true"
set "HERMES_TELEGRAM_HIDE_MENU=true"
"d:\4.1\hermes agent\installs\63101e72611a5de5\environments\b04673c67a114d1aa7fd5fdaf48398e0\venv\Scripts\python.exe" -m hermes_cli.main gateway run
exit /b 0
