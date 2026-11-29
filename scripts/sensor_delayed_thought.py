"""Pre-run guard & context printer for Lily's organic delayed thought (stdlib + sensor_lib)."""

from __future__ import annotations

import time

from sensor_lib import (
    detect_avoid_topics,
    extract_avoid_openers,
    format_time_wita_label,
    get_day_context,
    get_last_real_user_message_ts,
    get_recent_conversation,
    get_weather,
    has_unanswered_initiative,
    is_closing_conversation,
    is_in_awake_window,
    is_sulking_active,
    load_state,
    now_local,
    record_initiative_sent,
    save_state,
)


def main() -> None:
    now = now_local()
    if not is_in_awake_window(now):
        print('{"wakeAgent": false}')
        return

    now_ts = time.time()
    state = load_state()
    anchor_ts = float(state.get("delayed_thought_anchor_ts") or 0.0)
    last_user_ts = get_last_real_user_message_ts()

    if anchor_ts <= 0.0 or last_user_ts > anchor_ts:
        print('{"wakeAgent": false}')
        return
    if is_sulking_active(state, now_ts) or has_unanswered_initiative(state, last_user_ts):
        print('{"wakeAgent": false}')
        return

    recent = get_recent_conversation(limit=4)
    if not recent or is_closing_conversation(recent):
        print('{"wakeAgent": false}')
        return

    avoid_topics = detect_avoid_topics(limit=10)
    avoid_openers = extract_avoid_openers(limit=5)
    weather = get_weather()
    record_initiative_sent(state, now_ts)
    state["delayed_thought_anchor_ts"] = None
    save_state(state)

    recent_fmt = " | ".join(f"{'Lawan' if r == 'user' else 'Lily'}: {t}" for r, t in recent)
    lines = [
        f"TIME_WITA={format_time_wita_label(now)} ({now.strftime('%Y-%m-%d')})",
        f"DAY_CONTEXT={get_day_context(now)}",
        f"WEATHER={weather['summary']}",
        "BUBBLE_HINT=1 bubble singkat (3-12 kata, tanpa ||)",
        f"RECENT_CHAT={recent_fmt}",
    ]
    if avoid_topics:
        lines.append("AVOID_TOPICS=" + ", ".join(avoid_topics))
    if avoid_openers:
        lines.append("AVOID_OPENERS=" + ", ".join(avoid_openers))
    lines.append("EVENT: DELAYED_THOUGHT | note=pikiran susulan singkat yang nyambung natural dari chat terakhir")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
