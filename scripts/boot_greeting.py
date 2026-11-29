"""Windows logon runner that triggers one natural Lily greeting after boot."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import msvcrt
import os
import random
import re
import socket
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

from sensor_lib import (
    HERMES_HOME,
    TZ,
    is_on_cooldown,
    load_state,
    now_local,
    save_state,
    set_cooldown,
)

BOOT_GREETING_COOLDOWN_MINUTES = 240
BOOT_JOB_NAME = "Sapaan Laptop Nyala"
READY_TIMEOUT_SECONDS = 180
POLL_INTERVAL_SECONDS = 3
HUMAN_DELAY_MIN_SECONDS = 15
HUMAN_DELAY_MAX_SECONDS = 35
ROUTER_HOST = "127.0.0.1"
ROUTER_PORT = 20128
LOG_PATH = HERMES_HOME / "logs" / "boot_greeting.log"
LOCK_PATH = HERMES_HOME / "logs" / "boot_greeting.lock"
GATEWAY_STATE_PATH = HERMES_HOME / "gateway_state.json"

BOOT_JOB_PROMPT = (
    "Sapa lawan bicara duluan secara natural sesuai TIME_SLOT, DAY_CONTEXT, WEATHER, dan BOOT_MOOD "
    "dari output script. DILARANG menyebut laptop/PC baru nyala, boot, atau istilah sistem — "
    "anggap saja kamu memang lagi pengen nyapa duluan lewat chat. Jika MOOD_STATE=SULKING_JUDES, "
    "sapa 1 bubble singkat agak judes/cemberut sesuai jam tanpa emoji dan tanpa wkwk. "
    "Jika MOOD_STATE=NORMAL, sapa santai & hangat sesuai mood dan BUBBLE_HINT, jangan mengulang "
    "pembuka dari RECENT_MESSAGES, emoji sangat hemat dan harus cocok dengan jam sekarang."
)


def _log(msg: str) -> None:
    try:
        LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        stamp = now_local().strftime("%Y-%m-%d %H:%M:%S")
        with LOG_PATH.open("a", encoding="utf-8") as fh:
            fh.write(f"[{stamp}] {msg}\n")
    except OSError:
        pass


def _acquire_lock():
    """Acquire non-blocking exclusive file lock so concurrent runs exit cleanly."""
    LOCK_PATH.parent.mkdir(parents=True, exist_ok=True)
    fh = LOCK_PATH.open("a+b")
    try:
        fh.seek(0, os.SEEK_END)
        if fh.tell() == 0:
            fh.write(b"1")
            fh.flush()
        fh.seek(0)
        msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
        return fh
    except OSError:
        fh.close()
        return None


def _configured_router_endpoints() -> list[tuple[str, int]]:
    """Read configured model.base_url host/port from config.yaml with safe fallbacks."""
    cfg_path = HERMES_HOME / "config.yaml"
    endpoints: list[tuple[str, int]] = []
    try:
        text = cfg_path.read_text(encoding="utf-8")
        m_model = re.search(r"(?ms)^model:\s*\n((?:\s+.*\n)+)", text)
        block = m_model.group(1) if m_model else text
        m_url = re.search(r"^\s+base_url:\s*['\"]?([^\s'\"]+)", block, re.MULTILINE)
        if m_url:
            parsed = urlparse(m_url.group(1))
            if parsed.hostname:
                port = parsed.port or (443 if parsed.scheme == "https" else 80)
                endpoints.append((parsed.hostname, int(port)))
    except OSError:
        pass
    for fallback in (("127.0.0.1", 18900), (ROUTER_HOST, ROUTER_PORT)):
        if fallback not in endpoints:
            endpoints.append(fallback)
    return endpoints


def _is_router_ready() -> bool:
    for host, port in _configured_router_endpoints():
        try:
            with socket.create_connection((host, port), timeout=2.0):
                return True
        except OSError:
            continue
    return False


def _is_gateway_ready(now_ts: float) -> bool:
    try:
        data = json.loads(GATEWAY_STATE_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    if data.get("gateway_state") != "running":
        return False
    telegram_state = data.get("platforms", {}).get("telegram", {}).get("state")
    if telegram_state != "connected":
        return False
    raw_updated = data.get("updated_at")
    if not raw_updated:
        return False
    try:
        updated_dt = dt.datetime.fromisoformat(str(raw_updated))
        if updated_dt.tzinfo is None:
            updated_dt = updated_dt.replace(tzinfo=TZ)
    except ValueError:
        return False
    return abs(now_ts - updated_dt.timestamp()) <= 180.0


def _wait_until_ready(timeout_sec: int) -> bool:
    deadline = time.monotonic() + max(0, timeout_sec)
    while True:
        if _is_router_ready() and _is_gateway_ready(time.time()):
            return True
        if time.monotonic() >= deadline:
            return False
        time.sleep(POLL_INTERVAL_SECONDS)


def _ensure_hermes_env() -> None:
    os.environ["HERMES_HOME"] = str(HERMES_HOME)
    os.environ["HERMES_DISABLE_LAZY_INSTALLS"] = "true"
    repo_root = str(HERMES_HOME / "hermes-agent")
    if repo_root not in sys.path:
        sys.path.insert(0, repo_root)


def _cleanup_old_boot_jobs() -> None:
    from cron.jobs import list_jobs, remove_job

    for job in list_jobs(include_disabled=True):
        if job.get("name") == BOOT_JOB_NAME:
            remove_job(job["id"])


def _schedule_boot_greeting() -> dict:
    _ensure_hermes_env()
    from cron.scheduler import create_job_with_scheduler_registration

    _cleanup_old_boot_jobs()
    run_at = (now_local() + dt.timedelta(seconds=3)).isoformat()
    return create_job_with_scheduler_registration(
        prompt=BOOT_JOB_PROMPT,
        schedule=run_at,
        name=BOOT_JOB_NAME,
        repeat=1,
        script="sensor_boot.py",
        deliver="telegram:5617508091",
        origin={
            "platform": "telegram",
            "chat_id": "5617508091",
            "chat_name": "kontak",
            "user_id": "5617508091",
        },
        attach_to_session=True,
        grace_minutes=5,
        wrap_response=False,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Trigger Lily's boot greeting when laptop starts.")
    parser.add_argument("--dry-run", action="store_true", help="Check readiness and cooldown without mutating state.")
    parser.add_argument(
        "--cooldown-minutes",
        type=int,
        default=BOOT_GREETING_COOLDOWN_MINUTES,
        help="Minimum minutes between boot greetings (default: 240).",
    )
    args = parser.parse_args(argv)

    lock_fh = _acquire_lock()
    if lock_fh is None:
        _log("Skipped: another boot_greeting instance is already running.")
        return 0

    try:
        state = load_state()
        if is_on_cooldown(state, "boot_greeting", args.cooldown_minutes, time.time()):
            _log(f"Skipped: boot_greeting cooldown ({args.cooldown_minutes}m) active.")
            if args.dry_run:
                print("SKIP_COOLDOWN")
            return 0

        timeout = 5 if args.dry_run else READY_TIMEOUT_SECONDS
        if not _wait_until_ready(timeout):
            _log(f"Skipped: router/gateway not ready within {timeout}s.")
            if args.dry_run:
                print("SKIP_NOT_READY")
            return 0

        if args.dry_run:
            print("WOULD_SCHEDULE_BOOT_GREETING")
            return 0

        delay = random.uniform(HUMAN_DELAY_MIN_SECONDS, HUMAN_DELAY_MAX_SECONDS)
        _log(f"Services ready; waiting {delay:.1f}s before scheduling boot greeting.")
        time.sleep(delay)

        state = load_state()
        now_ts = time.time()
        if is_on_cooldown(state, "boot_greeting", args.cooldown_minutes, now_ts):
            _log("Skipped after delay: boot_greeting cooldown already active.")
            return 0

        cooldowns = state.setdefault("cooldowns", {})
        had_cd = "boot_greeting" in cooldowns
        prev_cd = cooldowns.get("boot_greeting")
        had_last_ts = "last_boot_greeting_ts" in state
        prev_last_ts = state.get("last_boot_greeting_ts")

        set_cooldown(state, "boot_greeting", now_ts)
        state["last_boot_greeting_ts"] = now_ts
        save_state(state)

        try:
            job = _schedule_boot_greeting()
            _log(f"Scheduled boot greeting job {job.get('id')} ({BOOT_JOB_NAME}).")
            return 0
        except Exception as exc:
            reverted = load_state()
            rev_cd = reverted.setdefault("cooldowns", {})
            if had_cd:
                rev_cd["boot_greeting"] = prev_cd
            else:
                rev_cd.pop("boot_greeting", None)
            if had_last_ts:
                reverted["last_boot_greeting_ts"] = prev_last_ts
            else:
                reverted.pop("last_boot_greeting_ts", None)
            save_state(reverted)
            _log(f"Failed to schedule boot greeting (cooldown reverted): {exc}")
            return 1
    finally:
        try:
            lock_fh.seek(0)
            msvcrt.locking(lock_fh.fileno(), msvcrt.LK_UNLCK, 1)
        except OSError:
            pass
        lock_fh.close()


if __name__ == "__main__":
    raise SystemExit(main())
