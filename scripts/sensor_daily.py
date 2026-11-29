"""Daily context printer for scheduled Hermes Telegram greetings."""

from __future__ import annotations

import argparse
import random
import time

from sensor_lib import (
    detect_avoid_topics,
    detect_pc_activity,
    extract_avoid_openers,
    format_time_wita_label,
    get_day_context,
    get_intimacy_level,
    get_last_real_user_message_ts,
    get_recent_conversation,
    get_recent_proactive_messages,
    get_weather,
    had_late_night_chat_today,
    has_unanswered_initiative,
    is_closing_conversation,
    is_sulking_active,
    load_state,
    mark_proactive_sent,
    now_local,
    pick_bubble_hint,
    pick_daily_angle,
    record_initiative_sent,
    save_state,
    set_cooldown,
)


def _daily_slot_for_hour(hour: int) -> str:
    if 5 <= hour <= 10:
        return "pagi"
    if 15 <= hour <= 16:
        return "sore_gambar"
    if 17 <= hour <= 18:
        return "petang"
    if 21 <= hour <= 23:
        return "malam"
    return "harian"


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Print daily greeting context for Lily.")
    parser.add_argument("--dry-run", action="store_true", help="Compute output without writing state or sleeping.")
    parser.add_argument("--no-jitter", action="store_true", help="Skip random pre-send delay.")
    parser.add_argument("--force", action="store_true", help="Bypass recent-chat & probabilistic skip guards.")
    args = parser.parse_args(argv)

    now = now_local()
    today = now.strftime("%Y-%m-%d")
    now_ts = time.time()
    state = load_state()

    last_boot_ts = state.get("last_boot_greeting_ts")
    if 5 <= now.hour <= 10 and last_boot_ts is not None and (now_ts - float(last_boot_ts)) < 45 * 60:
        print('{"wakeAgent": false}')
        return

    last_user_ts = get_last_real_user_message_ts()
    quiet_sec = (now_ts - last_user_ts) if last_user_ts > 0 else 999999.0
    if not args.force and not args.dry_run and quiet_sec < 20 * 60:
        print('{"wakeAgent": false}')
        return

    slot = _daily_slot_for_hour(now.hour)
    is_early_morning = 6 <= now.hour <= 7
    is_late_morning = 8 <= now.hour <= 10
    slept_late = had_late_night_chat_today(now) if (is_early_morning or is_late_morning) else False
    if not args.force and not args.dry_run:
        if is_early_morning and slept_late:
            print('{"wakeAgent": false}')
            return
        if is_late_morning and state.get("morning_greeted_date") == today:
            print('{"wakeAgent": false}')
            return

    sulking = is_sulking_active(state, now_ts)
    if not args.force and not args.dry_run and not sulking and slot == "petang":
        if random.random() >= 0.65:
            print('{"wakeAgent": false}')
            return

    if not args.force and not args.dry_run and not sulking and has_unanswered_initiative(state, last_user_ts):
        # Allow core morning/night check-ins, skip mid-day routine if an initiative is still waiting.
        if slot in ("sore_gambar", "petang"):
            print('{"wakeAgent": false}')
            return

    recent_chat = get_recent_conversation(limit=4)
    if not args.force and not args.dry_run and not sulking and slot == "petang" and is_closing_conversation(recent_chat):
        print('{"wakeAgent": false}')
        return

    if not args.dry_run and not args.no_jitter:
        time.sleep(random.uniform(0.0, 12.0))
        now = now_local()
        today = now.strftime("%Y-%m-%d")
        now_ts = time.time()

    weather = get_weather()
    activity = detect_pc_activity()
    if activity["drawing_app"]:
        state["drew_date"] = today
    if activity["gaming_app"] and not args.dry_run:
        state["last_game"] = activity["gaming_app"]
        set_cooldown(state, "game_started", now_ts)

    drew_today = state.get("drew_date") == today
    angle_id = None
    angle_desc = None
    if sulking:
        mood_state = "SULKING_JUDES"
        bubble_hint = (
            "1 bubble singkat dingin-kalem tetap peduli sesuai waktu (rangkai kalimat sendiri, "
            "tanpa emoji, tanpa wkwk)"
        )
    else:
        mark_proactive_sent(state, "daily_scheduled", now_ts)
        record_initiative_sent(state, now_ts)
        mood_state = "NORMAL"
        bubble_hint = pick_bubble_hint()
        if slot == "pagi" and activity["drawing_app"]:
            angle_id = "pagi_lihat_gambar"
            angle_desc = (
                "sapa pagi hangat sambil nyeletuk halus baru bangun lihat notif Steam kamu lagi buka "
                "aplikasi gambar, ingetin santai jangan lupa sarapan atau istirahat mata "
                "(rangkai kalimat sendiri, jangan template)"
            )
        elif slot == "pagi" and activity["gaming_app"]:
            angle_id = "pagi_lihat_game"
            angle_desc = (
                "sapa pagi santai sambil nyeletuk halus baru bangun lihat notif Steam kamu udah main "
                "game pagi-pagi, ingetin santai jangan lupa sarapan atau minum "
                "(rangkai kalimat sendiri, jangan template)"
            )
        elif slot in ("pagi", "sore_gambar", "petang", "malam"):
            angle_id, angle_desc = pick_daily_angle(state, slot)

    lvl, lvl_label, lvl_hint, _ = get_intimacy_level(state)

    if not args.dry_run:
        if is_early_morning or is_late_morning:
            state["morning_greeted_date"] = today
        save_state(state)

    recent = get_recent_proactive_messages(3)
    avoid_topics = detect_avoid_topics(limit=10)
    avoid_openers = extract_avoid_openers(limit=5)
    lines = [
        f"TIME_WITA={format_time_wita_label(now)} ({today})",
        f"DAY_CONTEXT={get_day_context(now)}",
        f"WEATHER={weather['summary']}",
        f"DREW_TODAY={'yes' if drew_today else 'no'}",
        f"ACTIVE_DRAWING_APP={activity['drawing_app'] or 'none'}",
        f"ACTIVE_GAME={activity['gaming_app'] or 'none'}",
        f"MOOD_STATE={mood_state}",
        f"BUBBLE_HINT={bubble_hint}",
        f"INTIMACY_LEVEL=Tahap {lvl} ({lvl_label}) | {lvl_hint}",
    ]
    if is_late_morning and slept_late:
        lines.append("SLEPT_LATE=yes")
    if angle_id and angle_desc:
        lines.append(f"DAILY_ANGLE={angle_id} | idea={angle_desc}")
    if recent_chat:
        recent_fmt = " | ".join(f"{'Lawan' if r == 'user' else 'Lily'}: {t}" for r, t in recent_chat[-4:])
        lines.append(f"RECENT_CHAT={recent_fmt}")
    if recent:
        lines.append("RECENT_MESSAGES=" + " ; ".join(recent))
    if avoid_topics:
        lines.append("AVOID_TOPICS=" + ", ".join(avoid_topics))
    if avoid_openers:
        lines.append("AVOID_OPENERS=" + ", ".join(avoid_openers))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
