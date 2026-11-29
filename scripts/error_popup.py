"""Local PC error logger & diagnostic PowerShell pop-up notifier (stdlib only)."""

from __future__ import annotations

import datetime as dt
import os
import subprocess
import time
from pathlib import Path
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Asia/Makassar")
HERMES_HOME = Path(__file__).resolve().parent.parent
LOGS_DIR = HERMES_HOME / "logs"
ALERTS_LOG = LOGS_DIR / "lily_alerts.log"
LAST_ALERT = LOGS_DIR / "last_alert.txt"
COOLDOWN_FILE = Path(__file__).resolve().parent / ".last_error_popup_ts"
SHOW_ALERT_PS1 = Path(__file__).resolve().parent / "show_alert.ps1"


def notify_pc_error(
    source: str,
    detail: str,
    *,
    cooldown_seconds: int = 60,
    open_terminal: bool = True,
) -> bool:
    """Record an error in logs/lily_alerts.log & last_alert.txt, and pop up a PC terminal."""
    try:
        LOGS_DIR.mkdir(parents=True, exist_ok=True)
        now_wita = dt.datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S WITA")
        clean_source = " ".join(str(source or "Hermes Error").split())[:120]
        clean_detail = " ".join(str(detail or "").split())[:600]

        entry = f"[{now_wita}] {clean_source}\nDetail: {clean_detail}\n"
        with ALERTS_LOG.open("a", encoding="utf-8") as fh:
            fh.write(entry + "---\n")
        LAST_ALERT.write_text(entry, encoding="utf-8")

        disabled = os.environ.get("HERMES_ERROR_POPUP_DISABLED", "").strip().lower()
        if not open_terminal or disabled in {"1", "true", "yes", "on"}:
            return False

        now_ts = time.time()
        last_ts = 0.0
        if COOLDOWN_FILE.exists():
            try:
                last_ts = float(COOLDOWN_FILE.read_text(encoding="utf-8").strip() or "0")
            except Exception:
                last_ts = 0.0
        if (now_ts - last_ts) < max(0, int(cooldown_seconds)):
            return False

        COOLDOWN_FILE.write_text(str(now_ts), encoding="utf-8")
        subprocess.Popen(
            [
                "powershell.exe",
                "-NoExit",
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(SHOW_ALERT_PS1),
            ],
            cwd=str(HERMES_HOME),
            creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0),
        )
        return True
    except Exception:
        return False
