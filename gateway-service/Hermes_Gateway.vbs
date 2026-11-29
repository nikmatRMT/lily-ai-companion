' Hermes Agent Gateway - Messaging Platform Integration
Option Explicit
Dim sh, env, existing_pp
Set sh = CreateObject("WScript.Shell")
Set env = sh.Environment("PROCESS")
env.Item("HERMES_HOME") = "d:\4.1\hermes agent"
env.Item("PYTHONIOENCODING") = "utf-8"
env.Item("HERMES_GATEWAY_DETACHED") = "1"
env.Item("HERMES_DISABLE_LAZY_INSTALLS") = "true"
env.Item("HERMES_TELEGRAM_TEXT_BATCH_DELAY_SECONDS") = "2.2"
env.Item("HERMES_GATEWAY_BUSY_ACK_ENABLED") = "false"
env.Item("HERMES_SILENT_SYSTEM_NOTICES") = "true"
env.Item("HERMES_TELEGRAM_HIDE_MENU") = "true"
env.Item("VIRTUAL_ENV") = "d:\4.1\hermes agent\installs\63101e72611a5de5\environments\b04673c67a114d1aa7fd5fdaf48398e0\venv"
existing_pp = env.Item("PYTHONPATH")
If Len(existing_pp) > 0 Then
  env.Item("PYTHONPATH") = "d:\4.1\hermes agent\hermes-agent;" & existing_pp
Else
  env.Item("PYTHONPATH") = "d:\4.1\hermes agent\hermes-agent"
End If
sh.CurrentDirectory = "d:\4.1\hermes agent"
sh.Run """d:\4.1\hermes agent\installs\63101e72611a5de5\environments\b04673c67a114d1aa7fd5fdaf48398e0\venv\Scripts\python.exe"" -m hermes_cli.main gateway run", 0, False
