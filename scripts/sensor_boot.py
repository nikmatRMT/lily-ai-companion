"""Boot context printer for Lily's Windows startup greeting (stdlib + sensor_lib)."""

from __future__ import annotations

import argparse
import datetime as dt
import random
import time

from sensor_lib import (
    extract_avoid_openers,
    format_time_wita_label,
    get_day_context,
    get_recent_proactive_messages,
    get_weather,
    is_sulking_active,
    load_state,
    mark_proactive_sent,
    now_local,
    pick_bubble_hint,
    save_state,
)

BOOT_TIME_MOODS: list[tuple[range, str, tuple[str, ...]]] = [
    (range(2, 5), "dini_hari", ("kaget tipis", "khawatir lembut", "heran santai")),
    (range(5, 11), "pagi", ("hangat santai", "ceria ringan", "agak ngantuk lucu")),
    (range(11, 15), "siang", ("santai akrab", "agak mager", "ngingetin makan siang")),
    (range(15, 18), "sore", ("rileks santai", "kalem suportif", "hangat sore")),
    (range(18, 23), "malam", ("hangat tenang", "kalem dewasa", "lembut santai")),
]
LATE_NIGHT_SLOT = ("larut_malam", ("lembut perhatian", "tenang menenangkan", "santai ngantuk"))


def get_boot_time_slot(hour: int) -> tuple[str, tuple[str, ...]]:
    """Map local WITA hour (0-23) to a time slot label and mood candidates."""
    for hours, slot, moods in BOOT_TIME_MOODS:
        if hour in hours:
            return slot, moods
    return LATE_NIGHT_SLOT


def _pick_non_repeating(options: tuple[str, ...], last_value: str | None) -> str:
    candidates = [opt for opt in options if opt != last_value] or list(options)
    return random.choice(candidates)


def build_boot_output(
    *,
    now: dt.datetime | None = None,
    now_ts: float | None = None,
    state: dict | None = None,
    weather: dict | None = None,
    recent: list[str] | None = None,
    dry_run: bool = False,
) -> str:
    """Build key-value context lines for Lily's laptop-boot greeting."""
    curr = now or now_local()
    ts = float(now_ts) if now_ts is not None else time.time()
    today = curr.strftime("%Y-%m-%d")
    curr_state = load_state() if state is None else state
    curr_weather = get_weather() if weather is None else weather
    recent_msgs = get_recent_proactive_messages(3) if recent is None else recent

    slot, mood_options = get_boot_time_slot(curr.hour)
    sulking = is_sulking_active(curr_state, ts)

    if sulking:
        mood_state = "SULKING_JUDES"
        boot_mood = "dingin-kalem singkat"
        bubble_hint = (
            "1 bubble singkat dingin-kalem tetap peduli sesuai waktu (rangkai kalimat sendiri, "
            "tanpa emoji, tanpa wkwk)"
        )
    else:
        mood_state = "NORMAL"
        boot_mood = _pick_non_repeating(mood_options, curr_state.get("last_boot_mood"))
        curr_state["last_boot_mood"] = boot_mood
        if not dry_run:
            mark_proactive_sent(curr_state, f"boot_greeting:{slot}", ts)
            save_state(curr_state)
        bubble_hint = pick_bubble_hint()

    avoid_openers = extract_avoid_openers(limit=5)
    lines = [
        f"TIME_WITA={format_time_wita_label(curr)} ({today})",
        f"TIME_SLOT={slot}",
        f"DAY_CONTEXT={get_day_context(curr)}",
        f"WEATHER={curr_weather['summary']}",
        f"MOOD_STATE={mood_state}",
        f"BOOT_MOOD={boot_mood}",
        f"BUBBLE_HINT={bubble_hint}",
    ]
    if recent_msgs:
        lines.append("RECENT_MESSAGES=" + " ; ".join(recent_msgs))
    if avoid_openers:
        lines.append("AVOID_OPENERS=" + ", ".join(avoid_openers))
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Print boot greeting context for Lily.")
    parser.add_argument("--dry-run", action="store_true", help="Compute output without writing sensor_state.json.")
    args = parser.parse_args(argv)
    print(build_boot_output(dry_run=args.dry_run))


if __name__ == "__main__":
    main()
