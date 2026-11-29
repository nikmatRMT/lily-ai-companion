"""Event-driven context sensor for proactive Lily remarks, random events & 3-stage ngambek."""

from __future__ import annotations

import random
import time

from sensor_lib import (
    HANGING_CHAT_KEYWORDS,
    activate_sulking,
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
    has_unanswered_initiative,
    is_closing_conversation,
    is_in_awake_window,
    is_on_cooldown,
    is_sulking_active,
    load_state,
    mark_proactive_sent,
    now_local,
    pick_anti_obsession_theme,
    pick_bubble_hint,
    record_initiative_sent,
    save_state,
    set_cooldown,
)

POUT_MOODS = {
    1: ("nanya pelan lagi sibuk atau tidur", "pengertian santai", "cek singkat tanpa mendesak"),
    2: ("sungkan halus kalau mengganggu", "kecewa tipis tapi sopan", "mengira lagi nggak pegang hp"),
    3: ("mundur tenang tapi tetap membuka pintu", "pamit kalem tanpa menyalahkan", "biarkan lanjut aktivitas dulu lalu kabari kalau senggang"),
}


def _pick_non_repeating(options: tuple, last_value: str | None):
    filtered = [opt for opt in options if opt != last_value]
    return random.choice(filtered or list(options))


def _clear_pending_proactive(state: dict) -> None:
    state["pending_proactive_ts"] = None
    state["pending_proactive_label"] = None
    state["pout_stage"] = 0


def main() -> None:
    now = now_local()
    if not is_in_awake_window(now):
        print('{"wakeAgent": false}')
        return

    today = now.strftime("%Y-%m-%d")
    now_ts = time.time()
    state = load_state()
    sulking = is_sulking_active(state, now_ts)

    weather = get_weather()
    activity = detect_pc_activity()
    last_user_ts = get_last_real_user_message_ts()

    events: list[str] = []
    entered_sulking_now = False

    # Priority 1: Check if a previous proactive message has gone unanswered
    pending_ts = state.get("pending_proactive_ts")
    if not sulking and pending_ts is not None:
        if last_user_ts > float(pending_ts):
            _clear_pending_proactive(state)
        else:
            elapsed_min = (now_ts - float(pending_ts)) / 60.0
            pout_stage = int(state.get("pout_stage") or 0)
            label = str(state.get("pending_proactive_label") or "chat")

            if pout_stage == 0 and elapsed_min >= 30:
                mood = _pick_non_repeating(POUT_MOODS[1], state.get("last_pout_mood"))
                state["pout_stage"] = 1
                state["last_pout_mood"] = mood
                events.append(
                    f"EVENT: POUT_STAGE_1 | elapsed={int(elapsed_min)}m | mood={mood} | prev={label}"
                )
            elif pout_stage == 1 and elapsed_min >= 90:
                mood = _pick_non_repeating(POUT_MOODS[2], state.get("last_pout_mood"))
                state["pout_stage"] = 2
                state["last_pout_mood"] = mood
                events.append(
                    f"EVENT: POUT_STAGE_2 | elapsed={int(elapsed_min)}m | mood={mood} | prev={label}"
                )
            elif pout_stage == 2 and elapsed_min >= 180:
                mood = _pick_non_repeating(POUT_MOODS[3], state.get("last_pout_mood"))
                state["last_pout_mood"] = mood
                coax = activate_sulking(state, now_ts, reason=label)
                sulking = True
                entered_sulking_now = True
                events.append(
                    f"EVENT: POUT_STAGE_3 | elapsed={int(elapsed_min)}m | mood={mood} | prev={label} | coax={coax}"
                )

    # Priority 2: PC activity & weather transitions (still fires while sulking, in judes mood)
    if not events:
        drawing_app = activity["drawing_app"]
        if drawing_app:
            was_drew = state.get("drew_date") == today
            state["drew_date"] = today
            if not was_drew and not is_on_cooldown(state, "drawing_started", 360, now_ts):
                set_cooldown(state, "drawing_started", now_ts)
                events.append(f"EVENT: DRAWING_STARTED | app={drawing_app}")

        gaming_app = activity["gaming_app"]
        prev_game = state.get("last_game")
        state["last_game"] = gaming_app
        if gaming_app and not prev_game and not is_on_cooldown(state, "game_started", 180, now_ts):
            set_cooldown(state, "game_started", now_ts)
            events.append(f"EVENT: GAME_STARTED | game={gaming_app}")

        if weather["ok"]:
            curr_group = weather["group"]
            prev_group = state.get("last_weather_group", "")
            state["last_weather_group"] = curr_group

            rain_transition = curr_group in ("rain", "drizzle", "thunderstorm") and prev_group != curr_group
            heat_transition = (
                weather["temp_c"] is not None
                and weather["temp_c"] >= 34
                and prev_group != "hot"
            )

            if (rain_transition or heat_transition) and not is_on_cooldown(state, "weather_alert", 240, now_ts):
                if heat_transition and not rain_transition:
                    state["last_weather_group"] = "hot"
                set_cooldown(state, "weather_alert", now_ts)
                events.append(f"EVENT: WEATHER_ALERT | weather={weather['summary']}")

        if events and not sulking:
            mark_proactive_sent(state, events[0].split("|")[0].strip(), now_ts)
            record_initiative_sent(state, now_ts)

    recent_chat: list[tuple[str, str]] = []
    avoid_topics: list[str] = []

    # Priority 2.5: Contextual Follow-Up (25-75 min silence after unfinished chat)
    if not events and not sulking and not has_unanswered_initiative(state, last_user_ts):
        if state.get("followup_date") != today:
            state["followup_date"] = today
            state["followup_count"] = 0
        followup_count = int(state.get("followup_count") or 0)
        quiet_sec = (now_ts - last_user_ts) if last_user_ts > 0 else 999999.0

        if (
            followup_count < 2
            and 25 * 60 <= quiet_sec <= 75 * 60
            and not is_on_cooldown(state, "contextual_followup", 180, now_ts)
            and not is_on_cooldown(state, "delayed_thought", 60, now_ts)
        ):
            recent_chat = get_recent_conversation(limit=5)
            if recent_chat and not is_closing_conversation(recent_chat):
                last_user_msg = next((t.lower() for r, t in reversed(recent_chat) if r == "user"), "")
                is_hanging = any(kw in last_user_msg for kw in HANGING_CHAT_KEYWORDS)
                prob = 0.45 if is_hanging else 0.25
                if random.random() < prob:
                    state["followup_count"] = followup_count + 1
                    set_cooldown(state, "contextual_followup", now_ts)
                    set_cooldown(state, "random_event", now_ts)
                    record_initiative_sent(state, now_ts)
                    mark_proactive_sent(state, "contextual_followup", now_ts)
                    avoid_topics = detect_avoid_topics(limit=10)
                    events.append("EVENT: CONTEXTUAL_FOLLOWUP | note=sambung obrolan terakhir jika masih menggantung, atau [SILENT]")

    # Priority 3: Anti-Obsession Random Initiative (paused during active sulking or unanswered initiative)
    if not events and not sulking and not has_unanswered_initiative(state, last_user_ts):
        if state.get("random_event_date") != today:
            state["random_event_date"] = today
            state["random_event_count"] = 0

        count_today = int(state.get("random_event_count") or 0)
        quiet_sec = (now_ts - last_user_ts) if last_user_ts > 0 else 999999.0

        if (
            count_today < 4
            and quiet_sec >= 60 * 60
            and not is_on_cooldown(state, "random_event", 120, now_ts)
            and random.random() < 0.28
        ):
            if not recent_chat:
                recent_chat = get_recent_conversation(limit=5)
            if not recent_chat or not is_closing_conversation(recent_chat) or quiet_sec >= 180 * 60:
                avoid_topics = detect_avoid_topics(limit=10)
                extra_general: list[tuple[str, str]] = []
                if now.hour >= 22 or now.hour < 2:
                    extra_general.append(("tanya_begadang", "nanya santai masih melek atau udah ngantuk"))
                theme_id, theme_desc = pick_anti_obsession_theme(
                    state,
                    now_ts,
                    avoid_topics,
                    extra_general=extra_general,
                )
                state["random_event_count"] = count_today + 1
                set_cooldown(state, "random_event", now_ts)
                record_initiative_sent(state, now_ts)
                mark_proactive_sent(state, f"random_event:{theme_id}", now_ts)
                events.append(f"EVENT: RANDOM_EVENT | theme={theme_id} | idea={theme_desc}")

    lvl, lvl_label, lvl_hint, _ = get_intimacy_level(state)
    save_state(state)

    if not events:
        print('{"wakeAgent": false}')
        return

    mood_state = "SULKING_JUDES" if (sulking and not entered_sulking_now) else "NORMAL"
    bubble_hint = (
        "1 bubble singkat dingin-kalem tetap peduli sesuai cuaca/aktivitas (rangkai kalimat sendiri, tanpa emoji, tanpa wkwk)"
        if mood_state == "SULKING_JUDES"
        else pick_bubble_hint()
    )
    recent = get_recent_proactive_messages(3)
    avoid_openers = extract_avoid_openers(limit=5)
    lines = [
        f"TIME_WITA={format_time_wita_label(now)} ({today})",
        f"DAY_CONTEXT={get_day_context(now)}",
        f"WEATHER={weather['summary']}",
        f"MOOD_STATE={mood_state}",
        f"BUBBLE_HINT={bubble_hint}",
        f"INTIMACY_LEVEL=Tahap {lvl} ({lvl_label}) | {lvl_hint}",
    ]
    if recent:
        lines.append("RECENT_MESSAGES=" + " ; ".join(recent))
    if any(e.startswith("EVENT: CONTEXTUAL_FOLLOWUP") or e.startswith("EVENT: RANDOM_EVENT") for e in events):
        if recent_chat:
            recent_fmt = " | ".join(f"{'Lawan' if r == 'user' else 'Lily'}: {t}" for r, t in recent_chat[-4:])
            lines.append(f"RECENT_CHAT={recent_fmt}")
        if avoid_topics:
            lines.append("AVOID_TOPICS=" + ", ".join(avoid_topics))
    if avoid_openers:
        lines.append("AVOID_OPENERS=" + ", ".join(avoid_openers))
    lines.extend(events)
    print("\n".join(lines))


if __name__ == "__main__":
    main()
