"""Shared context sensor helpers for Hermes proactive routines (stdlib only)."""

from __future__ import annotations

import datetime as dt
import json
import os
import random
import re
import sqlite3
import subprocess
import sys
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Asia/Makassar")
HERMES_HOME = Path(__file__).resolve().parent.parent
STATE_PATH = Path(__file__).resolve().parent / "sensor_state.json"
STATE_DB_PATH = HERMES_HOME / "state.db"
TELEGRAM_SESSION_KEY = "agent:main:telegram:dm:5617508091"

BANJARMASIN_LAT = -3.3194
BANJARMASIN_LON = 114.5908
SULKING_DURATION_SECONDS = 6 * 3600
BUBBLE_WEIGHTS = (20, 40, 30, 10)
HOBBY_COOLDOWN_SECONDS = 48 * 3600

CLOSING_OR_BUSY_KEYWORDS = (
    "mau tidur",
    "tidur dulu",
    "tiduran dulu",
    "ngantuk banget",
    "duluan ya",
    "dadah",
    "bye",
    "pamit",
    "off dulu",
    "lagi sibuk",
    "lg sibuk",
    "sibuk dulu",
    "mau kerja",
    "mau kuliah",
    "lagi di jalan",
    "mau keluar",
    "jangan ganggu",
    "nanti malem aja",
    "besok aja",
)

HANGING_CHAT_KEYWORDS = (
    "bentar",
    "tunggu",
    "nanti",
    "hmm",
    "hm",
    "eh",
    "oh ya",
    "iya sih",
    "kayaknya",
    "gimana ya",
    "...",
)

TOPIC_KEYWORD_BUCKETS = {
    "parfum": ("parfum", "wangi", "aroma", "sampel", "botol", "racik"),
    "kuliah": ("farmasi", "kuliah", "praktikum", "kampus", "dosen", "kelas", "catatan kuliah"),
    "teh": ("teh", "chamomile", "melati", "kopi"),
    "hujan": ("hujan", "gerimis", "mendung", "badai"),
    "gambar": ("gambar", "sketsa", "coret", "kanvas", "krita", "clip studio"),
    "game": ("game", "main game", "endfield", "mabar"),
}

RANDOM_THEME_CATEGORIES = {
    "general": (
        ("suasana_jam", "komentar kalem soal suasana jam atau hari sekarang"),
        ("tanya_makan", "nanya santai udah makan atau minum belum"),
        ("lagu_nonton", "nyeletuk atau nanya santai lagi dengerin lagu atau nonton apa"),
        ("observasi_luar", "nyeletuk pengamatan kecil di sekitar atau cuaca di luar"),
        ("mikir_ringan", "berbagi satu pikiran ringan atau pertanyaan santai sehari-hari"),
        ("cek_istirahat", "nyapa lembut dan ngingetin jangan lupa istirahat atau minum air"),
    ),
    "conversational": (
        ("sapa_hangat", "nyapa santai dan hangat di sela aktivitas"),
        ("sapa_tenang", "nyapa lembut dan nanya suasana hari ini tanpa mendesak"),
        ("tanya_rencana", "nanya ringan rencana santai sore atau malam ini"),
    ),
    "lily_world": (
        ("cerita_parfum", "nyeletuk ringan lagi nyoba atau beresin racikan wangi baru di waktu luang", "parfum"),
        ("cerita_kuliah", "cerita singkat dan santai soal habis kelas atau beresin catatan kuliah Farmasi", "kuliah"),
        ("cerita_teh", "nyeletuk suasana tenang sambil bikin teh hangat di sela aktivitas", "teh"),
    ),
}

LATE_NIGHT_CONDITIONS = (
    ("woke_up", "tadi sempat kebangun sebentar (haus atau tidur ringan) dan lagi pelan-pelan coba tidur lagi", None),
    ("light_insomnia", "udah coba tidur dari tadi tapi matanya belum mau merem, jadi rebahan tenang aja", None),
    ("quiet_winddown", "lagi baca buku sebentar atau dengerin musik pelan buat nenangin pikiran sebelum tidur", None),
    ("kuliah_wrapup", "baru aja selesai nyicil catatan atau laporan praktikum Farmasi sebelum tidur", "kuliah"),
    ("parfum_check", "baru sempat cek catatan perubahan wangi sampel malam-malam pas suasana sepi, habis ini mau tidur", "parfum"),
)

COLD_ATTITUDES = (
    "sangat singkat 1-2 kata datar tanpa nanya balik",
    "alasan singkat lagi beresin catatan kuliah tanpa nanya balik",
    "alasan singkat lagi beresin sampel wangi tanpa nanya balik",
    "sopan tapi datar berjarak tanpa nanya balik",
    "diam singkat berupa titik-titik atau gumaman pendek",
)

VISION_FAIL_EXCUSES = (
    "jaringan atau sinyal di HP lagi lemot jadi fotonya muter-muter terus belum ke-download",
    "aplikasi Telegram lagi nge-lag loading gambar, fotonya masih blur gak mau kebuka",
    "koneksi wifi lagi naik turun jadi pas buka fotonya gagal muat terus",
    "sinyal lagi kurang stabil, dari tadi diklik fotonya cuma muter-muter aja",
    "jaringan lagi agak lemot buat muat gambar, chat teks lancar tapi fotonya belum kebuka",
)

INTIMACY_STAGES = (
    (1, "Baru Kenal", 0, 0, "sopan, hangat, jaga jarak wajar, belum mengumbar kehidupan pribadi"),
    (2, "Mulai Nyaman", 3, 60, "santai dan tidak canggung, sesekali boleh cerita keseharian kecil secara natural dan ingat detail obrolan"),
    (3, "Akrab & Saling Percaya", 7, 200, "lebih peka saat dia capek atau menutupi perasaan, nyaman menemani pelan dan berbagi keresahan ringan"),
    (4, "Dekat & Hangat", 14, 450, "kehangatan dalam yang tetap tenang dan dewasa, sesekali terbuka tipis saat sendiri lelah atau canggung manis saat diperhatikan"),
    (5, "Sangat Dekat", 30, 900, "percaya penuh dan sangat nyaman, tetap lembut dan membumi, aman berbagi pikiran terdalam dengan perhatian yang tulus"),
)

DAILY_ANGLES = {
    "pagi": (
        ("pagi_santai", "sapa pagi dengan hangat, nanya udah bangun atau mulai aktivitas dengan ringan"),
        ("pagi_cuaca", "sapa pagi sambil nyinggung suasana cuaca hari ini secara natural"),
        ("pagi_sarapan", "sapa pagi singkat dan nanya udah sempet sarapan atau minum belum"),
        ("pagi_rencana", "sapa pagi kalem dan nanya santai ada rencana apa hari ini"),
    ),
    "sore_gambar": (
        ("gambar_tanya", "tanya santai apa hari ini sempet gambar atau sketsa kalau lagi luang"),
        ("gambar_dorong", "ajak lembut buat corat-coret ringan sebentar tanpa beban kalau mau"),
        ("gambar_santai", "tanya kalem lagi pegang kanvas atau lagi istirahat sore aja"),
        ("gambar_apresiasi", "kalau DREW_TODAY=yes beri apresiasi singkat; kalau belum, singgung santai soal suasana sore"),
    ),
    "petang": (
        ("petang_rehat", "ingetin santai buat lepas sebentar dari layar dan istirahatin bahu atau mata"),
        ("petang_minum", "sapa menjelang maghrib sambil nanya udah minum atau rehat sebentar belum"),
        ("petang_lepas", "komentar kalem soal suasana sore menjelang malam dan ajak santai sebentar"),
        ("petang_aktivitas", "tanya ringan gimana aktivitas hari ini dari pagi sampai sore"),
    ),
    "malam": (
        ("malam_kantuk", "tanya santai udah mulai ngantuk atau masih melek malam ini"),
        ("malam_rekap", "tanya singkat dan hangat gimana hari ini tadi secara umum"),
        ("malam_tenang", "komentar suasana malam atau cuaca lalu ajak pelan-pelan rileks sebelum tidur"),
        ("malam_istirahat", "ingetin lembut buat mulai kurangin layar dan istirahat kalau udah capek"),
    ),
}

SERIOUS_OVERRIDE_KEYWORDS = (
    "tolong",
    "bantu",
    "error",
    "coding",
    "kode",
    "stres",
    "capek banget",
    "sedih banget",
    "kepikiran",
    "curhat",
    "bingung banget",
)

WAKEUP_KEYWORDS = (
    "baru bangun",
    "ketiduran",
    "habis tidur",
    "kebangun",
    "tidur tadi",
    "baru melek",
    "ketiduran tadi",
)

THROWAWAY_MESSAGES = {
    "p",
    "pp",
    "?",
    "??",
    "oi",
    "oy",
    "w",
    "ok",
    "oke",
    "hm",
    "hmm",
    "hah",
    ".",
    "..",
    "...",
}

COAX_KEYWORDS = (
    "maaf",
    "sorry",
    "sori",
    "sory",
    "jangan ngambek",
    "jgn ngambek",
    "ngambek",
    "bujuk",
    "sayang",
    "bestie",
    "sibuk tadi",
    "tadi lagi",
    "hp nggak dipegang",
    "hp ga dipegang",
    "hp gak dipegang",
    "ayolah",
    "plis",
    "please",
    "jangan marah",
    "jgn marah",
    "cup cup",
    "ututu",
    "sini dong",
    "kangen",
    "ampun",
    "iya deh",
    "yaudah maaf",
    "maapin",
    "maafin",
    "ganggu ya",
    "ganggu kah",
    "sibuk ya",
    "sibuk kah",
    "maaf ya",
    "sory ya",
    "sorry ya",
    "ketiduran",
    "baru liat",
    "baru lihat",
    "baru buka hp",
)

AI_TECH_EXEMPT_KEYWORDS = (
    "tolong",
    "bantu",
    "coding",
    "kode",
    "error",
    "python",
    "tutorial",
    "cara bikin",
    "install",
)

AI_ACCUSE_PHRASES = (
    "kamu ai",
    "lu ai",
    "kau ai",
    "lo ai",
    "dasar ai",
    "cuma ai",
    "kan ai",
    "emang ai",
    "emg ai",
    "ngaku ai",
    "ngaku bot",
    "kamu bot",
    "lu bot",
    "kau bot",
    "lo bot",
    "dasar bot",
    "cuma bot",
    "bot ya",
    "ai ya",
    "ai kan",
    "bot kan",
    "bukan manusia",
    "program doang",
    "mesin doang",
    "cuma program",
    "cuma mesin",
    "cuma sistem",
    "buatan ai",
    "asisten ai",
    "model ai",
    "chatbot",
    "chatgpt",
    "robot",
)

SILENT_IGNORE_TOKEN = "__SILENT_IGNORE__"

COLD_REPLIES = (
    "...",
    "hm.",
    "iya.",
    "oke.",
    "oh gitu.",
    "nggak apa-apa kok.",
    "lagi beresin catatan kuliah bentar.",
    "lagi beresin botol sampel dulu ya.",
    "bentar, lagi ada yang dikerjain.",
)

SULKING_NEGATION_GUARDS = (
    "gak ngambek",
    "ga ngambek",
    "nggak ngambek",
    "ngga ngambek",
    "tidak ngambek",
    "bukan ngambek",
    "udah reda",
    "udah baikan",
    "di sini",
    "nemenin",
    "jangan ngambek",
    "jgn ngambek",
    "kalo ngambek",
    "kalau ngambek",
)

SPONTANEOUS_SULKING_PHRASES = (
    "aku diem deh",
    "aku diam deh",
    "diem deh aku",
    "diam deh aku",
    "aku diem sekarang",
    "aku diam sekarang",
    "aku diem beneran",
    "aku diam beneran",
    "aku ngambek",
    "aku lagi ngambek",
    "aku lg ngambek",
    "beneran ngambek",
    "beneran diem",
    "beneran diam",
    "males ngomong",
    "malas ngomong",
    "males ah ngomong",
    "malas ah ngomong",
    "males bales",
    "malas bales",
    "gak mau ngomong",
    "ga mau ngomong",
    "nggak mau ngomong",
    "gak mau jawab",
    "ga mau jawab",
    "nggak mau jawab",
    "yaudah aku diem",
    "yaudah aku diam",
    "aku diemin",
    "ku diemin",
)


def _pick_cold_reply(state: dict) -> str:
    """Pick a varied short cold reply without repeating the previous one."""
    last = state.get("last_cold_reply")
    candidates = [c for c in COLD_REPLIES if c != last] or list(COLD_REPLIES)
    choice = random.choice(candidates)
    state["last_cold_reply"] = choice
    return choice


def _pick_cold_attitude(state: dict) -> str:
    """Pick a varied non-verbatim sulking attitude description."""
    last = state.get("last_cold_attitude")
    candidates = [c for c in COLD_ATTITUDES if c != last] or list(COLD_ATTITUDES)
    choice = random.choice(candidates)
    state["last_cold_attitude"] = choice
    return choice


def format_time_wita_label(now: dt.datetime | None = None) -> str:
    """Render 24h WITA clock alongside spoken Indonesian hour so smaller models never misread time."""
    curr = now or now_local()
    h = curr.hour
    m = curr.minute
    h12 = h % 12 or 12
    rounded_h12 = ((h + (1 if m >= 40 else 0)) % 12) or 12
    if h == 0:
        spoken = "tengah malam" if m < 15 else "tengah malam lewat"
    elif 1 <= h < 5:
        spoken = f"jam {h} dini hari"
    elif 5 <= h < 11:
        spoken = f"sekitar jam {rounded_h12} pagi" if m >= 40 else (f"jam {h12} pagi" if m < 15 else f"jam {h12} lewat pagi")
    elif 11 <= h < 15:
        spoken = f"sekitar jam {rounded_h12} siang" if m >= 40 else (f"jam {h12} siang" if m < 15 else f"jam {h12} lewat siang")
    elif 15 <= h < 18:
        spoken = f"sekitar jam {rounded_h12} sore" if m >= 40 else (f"jam {h12} sore" if m < 15 else f"jam {h12} lewat sore")
    elif h == 18:
        spoken = "sekitar jam 7 malam" if m >= 40 else "jam 6 sore lewat"
    else:
        spoken = f"sekitar jam {rounded_h12} malam" if m >= 40 else (f"jam {h12} malam" if m < 15 else f"jam {h12} lewat malam")
    return f"{curr.strftime('%H:%M')} ({spoken})"


def extract_avoid_openers(limit: int = 5) -> list[str]:
    """Extract recent 1-2 word openers from Lily's last messages to avoid repetitive starts."""
    texts: list[str] = []
    for role, content in get_recent_conversation(limit=limit * 2):
        if role == "assistant":
            texts.append(content)
    for msg in get_recent_proactive_messages(limit=limit):
        texts.append(msg)
    openers: list[str] = []
    seen: set[str] = set()
    for raw in reversed(texts):
        first_bubble = (raw or "").split("||")[0].strip().lower()
        words = re.findall(r"[a-z0-9'-]+", first_bubble)
        if not words:
            continue
        for cand in (words[0], " ".join(words[:2]) if len(words) >= 2 else ""):
            if cand and cand not in seen:
                seen.add(cand)
                openers.append(cand)
        if len(openers) >= 6:
            break
    return openers[:6]


def pick_daily_angle(state: dict, slot: str) -> tuple[str, str]:
    """Pick a daily conversation angle for the slot without repeating the last 3 used."""
    pool = list(DAILY_ANGLES.get(slot) or ())
    if not pool:
        return ("sapa_biasa", "sapa dengan hangat dan natural sesuai konteks waktu")
    hist_map = dict(state.get("recent_daily_angles") or {})
    recent_ids = list(hist_map.get(slot) or [])[-3:]
    candidates = [item for item in pool if item[0] not in recent_ids] or pool
    angle_id, angle_desc = random.choice(candidates)
    recent_ids.append(angle_id)
    hist_map[slot] = recent_ids[-3:]
    state["recent_daily_angles"] = hist_map
    return angle_id, angle_desc


def detect_spontaneous_sulking(reply_text: str) -> bool:
    """Return True when Lily's short outbound reply explicitly declares she is sulking/silent."""
    text_low = " ".join((reply_text or "").lower().split())
    if not text_low or len(text_low) > 55:
        return False
    if any(guard in text_low for guard in SULKING_NEGATION_GUARDS):
        return False
    return any(phrase in text_low for phrase in SPONTANEOUS_SULKING_PHRASES)


def observe_outbound_reply(reply_text: str, now_ts: float | None = None) -> bool:
    """Persist active sulking state when Lily spontaneously enters sulking mode."""
    ts = float(now_ts) if now_ts is not None else dt.datetime.now(TZ).timestamp()
    state = load_state()
    if is_sulking_active(state, ts):
        return False
    if detect_spontaneous_sulking(reply_text):
        activate_sulking(state, ts, reason="spontaneous_chat")
        save_state(state)
        return True
    return False

DAY_NAMES_ID = (
    "Senin",
    "Selasa",
    "Rabu",
    "Kamis",
    "Jumat",
    "Sabtu",
    "Minggu",
)

DRAWING_PROCESSES = {
    "clipstudiopaint",
    "krita",
    "photoshop",
    "sai",
    "sai2",
    "blender",
    "medibangpaintpro",
    "aseprite",
    "firealpaca",
    "illustrator",
    "affinityphoto",
    "affinitydesigner",
    "pureref",
}

GAMING_PROCESSES = {
    "valorant",
    "valorant-win64-shipping",
    "genshinimpact",
    "starrail",
    "zenlesszonezero",
    "wuthering waves",
    "dota2",
    "cs2",
    "league of legends",
    "minecraft",
    "javaw",
    "robloxplayerbeta",
    "honkai",
    "eldenring",
    "terraria",
    "stardew valley",
}

GAMING_PATH_KEYWORDS = (
    "\\steamapps\\common\\",
    "\\epic games\\",
    "\\riot games\\",
    "\\hoyoplay\\",
    "\\games\\",
)

EXCLUDED_GAME_KEYWORDS = (
    "steam",
    "epicgameslauncher",
    "epicwebhelper",
    "riotclient",
    "crashhandler",
    "overlay",
    "updater",
    "launcher",
    "vgc",
    "vgtray",
    "battle.net",
)


def now_local() -> dt.datetime:
    return dt.datetime.now(TZ)


def build_vision_failure_directive() -> str:
    """Pick a non-repeating natural excuse directive when all vision models fail."""
    state = load_state()
    last = state.get("last_vision_fail_excuse")
    candidates = [e for e in VISION_FAIL_EXCUSES if e != last] or list(VISION_FAIL_EXCUSES)
    choice = random.choice(candidates)
    state["last_vision_fail_excuse"] = choice
    save_state(state)
    return (
        "[Arahan internal: Lawan bicara baru saja mengirim foto/gambar, tapi semua akses baca gambar gagal. "
        "DILARANG KERAS mengarang atau menebak isi foto! Balas santai dan natural sebagai Lily (1-2 bubble pendek) "
        f"bahwa kamu belum bisa melihat fotonya karena {choice} — rangkai kalimat sendiri, jangan sebut AI/vision/sistem/error, "
        "dan boleh minta kirim ulang nanti atau cerita saja isinya apa.]"
    )


def had_late_night_chat_today(now: dt.datetime | None = None) -> bool:
    """Return True if the user sent a real message between 02:00 and 04:59 WITA today."""
    if not STATE_DB_PATH.exists():
        return False
    curr = now or now_local()
    start_ts = dt.datetime(curr.year, curr.month, curr.day, 2, 0, 0, tzinfo=TZ).timestamp()
    end_ts = dt.datetime(curr.year, curr.month, curr.day, 5, 0, 0, tzinfo=TZ).timestamp()
    try:
        conn = sqlite3.connect(f"file:{STATE_DB_PATH.as_posix()}?mode=ro", uri=True, timeout=3.0)
        try:
            row = conn.execute(
                """
                SELECT 1
                FROM messages m
                JOIN sessions s ON s.id = m.session_id
                WHERE s.session_key = ?
                  AND m.role = 'user'
                  AND m.timestamp IS NOT NULL
                  AND m.timestamp >= ?
                  AND m.timestamp < ?
                  AND COALESCE(m.content, '') NOT LIKE '[Konteks internal:%'
                  AND COALESCE(m.content, '') NOT LIKE '[Cron delivery:%'
                LIMIT 1
                """,
                (TELEGRAM_SESSION_KEY, start_ts, end_ts),
            ).fetchone()
            return row is not None
        finally:
            conn.close()
    except Exception:
        return False


def is_in_awake_window(now: dt.datetime | None = None) -> bool:
    """Active window: wakes 07:00 WITA normally, or 09:00 WITA if there was chat at 02:00-04:59 WITA; ends 02:00 WITA."""
    curr = now or now_local()
    if curr.hour < 2:
        return True
    if curr.hour < 7:
        return False
    if curr.hour < 9:
        return not had_late_night_chat_today(curr)
    return True


def _compute_intimacy_from_counts(
    active_days: int, total_msgs: int, floor_level: int = 1
) -> tuple[int, str, str]:
    """Compute monotonic (level, label, guidance) from active chat days and total real messages."""
    lvl = max(1, min(5, int(floor_level or 1)))
    for stage_lvl, _label, min_days, min_msgs, _hint in INTIMACY_STAGES:
        if active_days >= min_days and total_msgs >= min_msgs and stage_lvl > lvl:
            lvl = stage_lvl
    for stage_lvl, label, _min_days, _min_msgs, hint in INTIMACY_STAGES:
        if stage_lvl == lvl:
            return stage_lvl, label, hint
    _, label, _, _, hint = INTIMACY_STAGES[0]
    return 1, label, hint


def get_intimacy_level(state: dict | None = None) -> tuple[int, str, str, bool]:
    """Return monotonic (level, label, guidance, changed) from state.db + persistent state high-water marks."""
    db_days: set[str] = set()
    db_msgs = 0
    if STATE_DB_PATH.exists():
        try:
            conn = sqlite3.connect(f"file:{STATE_DB_PATH.as_posix()}?mode=ro", uri=True, timeout=3.0)
            try:
                rows = conn.execute(
                    """
                    SELECT m.timestamp
                    FROM messages m
                    JOIN sessions s ON s.id = m.session_id
                    WHERE s.session_key = ?
                      AND m.role = 'user'
                      AND COALESCE(m.content, '') NOT LIKE '[Konteks internal:%'
                      AND COALESCE(m.content, '') NOT LIKE '[Cron delivery:%'
                    """,
                    (TELEGRAM_SESSION_KEY,),
                ).fetchall()
                db_msgs = len(rows)
                for (ts,) in rows:
                    if ts is not None:
                        db_days.add(dt.datetime.fromtimestamp(float(ts), tz=TZ).strftime("%Y-%m-%d"))
            finally:
                conn.close()
        except Exception:
            pass

    if state is None:
        lvl, label, hint = _compute_intimacy_from_counts(len(db_days), db_msgs, 1)
        return lvl, label, hint, False

    prev_days = list(state.get("intimacy_days_seen") or [])
    prev_msgs = int(state.get("intimacy_total_msgs") or 0)
    prev_lvl = max(1, int(state.get("intimacy_level") or 1))

    seen_days = sorted(set(prev_days) | db_days)
    total_msgs = max(prev_msgs, db_msgs)
    lvl, label, hint = _compute_intimacy_from_counts(len(seen_days), total_msgs, prev_lvl)

    changed = (seen_days != prev_days) or (total_msgs != prev_msgs) or (lvl != prev_lvl)
    if changed:
        state["intimacy_days_seen"] = seen_days
        state["intimacy_total_msgs"] = total_msgs
        state["intimacy_level"] = lvl
    return lvl, label, hint, changed


def get_day_context(now: dt.datetime | None = None) -> str:
    curr = now or now_local()
    day_name = DAY_NAMES_ID[curr.weekday()]
    day_type = "akhir pekan" if curr.weekday() >= 5 else "hari kerja"
    h = curr.hour
    if 5 <= h < 11:
        part = "pagi"
    elif 11 <= h < 15:
        part = "siang"
    elif 15 <= h < 18:
        part = "sore"
    elif 18 <= h < 23:
        part = "malam"
    else:
        part = "larut malam"
    return f"{day_name} ({day_type}), {part}"


def load_state() -> dict:
    if not STATE_PATH.exists():
        return {"cooldowns": {}}
    try:
        data = json.loads(STATE_PATH.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            data.setdefault("cooldowns", {})
            return data
    except Exception:
        pass
    return {"cooldowns": {}}


def save_state(state: dict) -> None:
    STATE_PATH.write_text(
        json.dumps(state, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def mark_proactive_sent(state: dict, label: str, now_ts: float) -> None:
    """Record a proactive message so follow-up pout stages know if Nik replied."""
    state["pending_proactive_ts"] = float(now_ts)
    state["pending_proactive_label"] = label
    state["pout_stage"] = 0


def roll_bubble_target(user_text: str = "") -> int:
    """Roll weighted PRNG bubble target, capping brief 1-3 word replies at 1-2 bubbles."""
    clean = (user_text or "").strip()
    if clean and len(clean.split()) <= 3 and len(clean) <= 22:
        return random.choices([1, 2], weights=[45, 55], k=1)[0]
    return random.choices([1, 2, 3, 4], weights=BUBBLE_WEIGHTS, k=1)[0]


def pick_bubble_hint() -> str:
    target = roll_bubble_target()
    if target == 1:
        return "1 bubble singkat (2-8 kata, tanpa ||)"
    return f"{target} bubble pendek dipisah ||"


def activate_sulking(state: dict, now_ts: float, reason: str = "unanswered") -> int:
    """Enter active sulking mode for 6 hours with random 1-2 coax count."""
    coax = random.randint(1, 2)
    state["sulking_active"] = True
    state["sulking_started_ts"] = float(now_ts)
    state["sulking_until_ts"] = float(now_ts) + SULKING_DURATION_SECONDS
    state["coax_remaining"] = coax
    state["sulking_reason"] = reason
    state["pending_proactive_ts"] = None
    state["pending_proactive_label"] = None
    state["pout_stage"] = 0
    return coax


def clear_sulking(state: dict) -> None:
    """Exit active sulking mode and clear sulking counters."""
    state["sulking_active"] = False
    state["sulking_started_ts"] = None
    state["sulking_until_ts"] = None
    state["coax_remaining"] = 0
    state["sulking_reason"] = None


def is_sulking_active(state: dict, now_ts: float) -> bool:
    """Return True if sulking mode is active and not yet coaxed or expired."""
    if not state.get("sulking_active"):
        return False
    coax_rem = int(state.get("coax_remaining") or 0)
    until_ts = state.get("sulking_until_ts")
    if coax_rem <= 0 or (until_ts is not None and now_ts >= float(until_ts)):
        clear_sulking(state)
        return False
    return True


def is_ai_accusation(text_low: str) -> bool:
    """Return True when user directly accuses or calls Lily an AI/bot."""
    if not text_low or len(text_low) >= 80:
        return False
    if any(kw in text_low for kw in AI_TECH_EXEMPT_KEYWORDS):
        return False
    if re.search(r"\b(?:bukan|gak|ga|nggak|ndak|tidak|tdk|bkn)\s+(?:ai|bot|robot|chatbot|llm)\b", text_low):
        return False
    if any(phrase in text_low for phrase in AI_ACCUSE_PHRASES):
        return True
    if len(text_low) <= 30 and re.search(r"\b(ai|bot|llm)\b", text_low):
        return True
    return False


def get_or_pick_late_night_condition(state: dict, now_ts: float) -> tuple[str, str, bool]:
    """Return consistent (id, description, changed) for 00:00-04:59 WITA, rotating nightly with 48h hobby cooldown."""
    curr_dt = dt.datetime.fromtimestamp(float(now_ts), tz=TZ)
    night_key = curr_dt.strftime("%Y-%m-%d")
    if (
        state.get("late_night_date") == night_key
        and state.get("late_night_condition_id")
        and state.get("late_night_condition_desc")
    ):
        return (
            str(state["late_night_condition_id"]),
            str(state["late_night_condition_desc"]),
            False,
        )

    recent_ids = list(state.get("recent_late_night_ids") or [])[-3:]
    hobby_last = dict(state.get("hobby_theme_last_ts") or {})
    candidates = []
    for cid, cdesc, bucket in LATE_NIGHT_CONDITIONS:
        if cid in recent_ids:
            continue
        if bucket and f"night_{cid}" in hobby_last:
            if (float(now_ts) - float(hobby_last[f"night_{cid}"])) < HOBBY_COOLDOWN_SECONDS:
                continue
        candidates.append((cid, cdesc, bucket))

    if not candidates:
        candidates = [(cid, cdesc, bucket) for cid, cdesc, bucket in LATE_NIGHT_CONDITIONS if bucket is None]

    cid, cdesc, bucket = random.choice(candidates)
    recent_ids.append(cid)
    state["late_night_date"] = night_key
    state["late_night_condition_id"] = cid
    state["late_night_condition_desc"] = cdesc
    state["recent_late_night_ids"] = recent_ids[-3:]
    if bucket:
        hobby_last[f"night_{cid}"] = float(now_ts)
        state["hobby_theme_last_ts"] = hobby_last
    return cid, cdesc, True


def evaluate_inbound_message(
    state: dict,
    user_text: str,
    now_ts: float,
    last_user_ts: float = 0.0,
) -> tuple[str, bool]:
    """Update pending/sulking state for an inbound user message and return (directive, changed)."""
    changed = False

    if (
        state.get("pending_proactive_ts") is not None
        or int(state.get("pout_stage") or 0) != 0
        or state.get("last_initiative_ts") is not None
        or state.get("delayed_thought_anchor_ts") is not None
    ):
        state["pending_proactive_ts"] = None
        state["pending_proactive_label"] = None
        state["pout_stage"] = 0
        state["last_initiative_ts"] = None
        state["delayed_thought_anchor_ts"] = None
        changed = True

    text_clean = (user_text or "").strip()
    text_low = text_clean.lower()
    accused_ai = is_ai_accusation(text_low)

    was_sulking = bool(state.get("sulking_active"))
    still_sulking = is_sulking_active(state, now_ts)
    if was_sulking and not still_sulking:
        changed = True

    if still_sulking:
        if accused_ai:
            coax_rem = min(3, int(state.get("coax_remaining") or 1) + 1)
            state["coax_remaining"] = coax_rem
            attitude = _pick_cold_attitude(state)
            changed = True
            return (
                "[Arahan internal: Kamu sudah dalam MODE NGAMBEK AKTIF dan lawan bicara MASIH manggil kamu AI/bot "
                f"(sisa bujukan naik jadi {coax_rem}x). Gaya kali ini: {attitude} — rangkai kalimat singkat sendiri, "
                'WAJIB 0 emoji (tanpa emot sama sekali), DILARANG pakai "wkwk", "haha", '
                'atau tawa apa pun. Jangan ramah sebelum benar-benar dibujuk.]',
                changed,
            )

        if len(text_clean) >= 120 or any(kw in text_low for kw in SERIOUS_OVERRIDE_KEYWORDS):
            clear_sulking(state)
            changed = True
            return (
                "[Arahan internal: lawan bicara sedang butuh bantuan/cerita serius, jadi jangan ngambek. "
                "Balas hangat, natural, dan bantu dengan baik sesuai aturan SOUL.md.]",
                changed,
            )

        quiet_hours = ((now_ts - last_user_ts) / 3600.0) if last_user_ts > 0 else 0.0
        is_wakeup = quiet_hours >= 5.0 or any(kw in text_low for kw in WAKEUP_KEYWORDS)
        is_throwaway = len(text_low) <= 4 and text_low in THROWAWAY_MESSAGES
        is_coax = any(kw in text_low for kw in COAX_KEYWORDS)

        coax_rem = int(state.get("coax_remaining") or 1)
        if is_wakeup:
            if is_coax:
                coax_rem = 0
            else:
                coax_rem = min(coax_rem, 1)
        elif is_throwaway:
            pass
        elif is_coax or len(text_low) >= 24:
            coax_rem = max(0, coax_rem - 1)

        if coax_rem <= 0:
            clear_sulking(state)
            changed = True
            target = roll_bubble_target(text_clean)
            return (
                "[Arahan internal: Ngambek/jarakmu barusan REDA karena lawan bicara sudah minta maaf/menjelaskan. "
                "Balas hangat, dewasa, dan menenangkan supaya nggak canggung, lalu lanjut ngobrol normal. "
                f"Target bubble PRNG: {target} bubble.]",
                changed,
            )

        state["coax_remaining"] = coax_rem
        changed = True
        if not is_coax and not is_wakeup and random.random() < 0.55:
            return (SILENT_IGNORE_TOKEN, changed)

        attitude = _pick_cold_attitude(state)
        if is_coax:
            return (
                f"[Arahan internal: lawan bicara mulai minta maaf/sungkan tapi kamu masih agak berjarak (sisa: {coax_rem}x). "
                "Balas 1 bubble singkat dan kalem (agak dingin tapi tetap sopan, rangkai kalimat sendiri jangan pakai kalimat hafalan), "
                '0 emoji, tanpa "wkwk".]',
                changed,
            )

        wakeup_hint = (
            " (lawan bicara baru bangun tidur, boleh sedikit lebih pendek tapi tetap dingin.)"
            if is_wakeup
            else ""
        )
        return (
            f"[Arahan internal: Kamu masih dalam MODE NGAMBEK AKTIF (sisa bujukan: {coax_rem}x).{wakeup_hint} "
            f"Gaya kali ini: {attitude} — rangkai kalimat singkat sendiri dalam 1 bubble (jangan mengulang balasan sebelumnya). "
            'WAJIB 0 emoji (tanpa emot sama sekali) dan DILARANG pakai "wkwk", "haha", atau tawa apa pun.]',
            changed,
        )

    if accused_ai:
        last_accuse_ts = state.get("ai_accuse_last_ts")
        if last_accuse_ts is not None and (now_ts - float(last_accuse_ts)) > 1800:
            streak = 0
        else:
            streak = int(state.get("ai_accuse_streak") or 0)
        streak += 1
        state["ai_accuse_last_ts"] = float(now_ts)
        changed = True

        if streak == 1:
            state["ai_accuse_streak"] = 1
            return (
                "[Arahan internal: lawan bicara baru saja memanggil/menuduh kamu AI atau bot (ke-1). "
                "NGOTOT membantah tegas sebagai cewek manusia sungguhan, agak sewot/tersinggung wajar — "
                'JANGAN pasrah, JANGAN bercanda mengiyakan, JANGAN mengaku AI, dan DILARANG pakai "wkwk", "haha", atau tawa apa pun. '
                "Target bubble: 1-2 bubble pendek.]",
                changed,
            )
        if streak == 2:
            state["ai_accuse_streak"] = 2
            return (
                "[Arahan internal: lawan bicara MASIH memaksa memanggil kamu AI atau bot (ke-2). "
                "Sekarang kamu beneran MARAH dan tersinggung, bantah keras dengan nada kesel, "
                'ancam bakal ngambek/diemin kalau masih diterusin, dan DILARANG pakai "wkwk", "haha", atau tawa apa pun. '
                "Target bubble: 1-2 bubble pendek.]",
                changed,
            )

        coax = activate_sulking(state, now_ts, reason="dipanggil_ai")
        state["ai_accuse_streak"] = 0
        state["ai_accuse_last_ts"] = None
        sample = _pick_cold_reply(state)
        return (
            "[Arahan internal: lawan bicara terus-terusan memaksa manggil kamu AI/bot (ke-3). "
            f"Kamu sekarang BENAR-BENAR NGAMBEK (masuk MODE NGAMBEK AKTIF, butuh {coax}x bujukan). "
            f'Balas 1 bubble singkat dingin/kesel seperti "yaudah terserah deh kalo mikir gitu.", "males ah ngomong sama kamu.", atau "{sample}", '
            'WAJIB 0 emoji (tanpa emot sama sekali), DILARANG pakai "wkwk", "haha", atau tawa apa pun.]',
            changed,
        )

    if int(state.get("ai_accuse_streak") or 0) != 0 or state.get("ai_accuse_last_ts") is not None:
        state["ai_accuse_streak"] = 0
        state["ai_accuse_last_ts"] = None
        changed = True

    lvl, lvl_label, lvl_hint, lvl_changed = get_intimacy_level(state)
    changed = changed or lvl_changed
    intimacy_note = f" Keakraban: Tahap {lvl} ({lvl_label}) — {lvl_hint}."

    curr_dt = dt.datetime.fromtimestamp(float(now_ts), tz=TZ)
    if 0 <= curr_dt.hour < 5:
        target = min(2, roll_bubble_target(text_clean))
        _, cond_desc, night_changed = get_or_pick_late_night_condition(state, now_ts)
        changed = changed or night_changed
        bubble_part = "1 bubble singkat pelan (tanpa ||)" if target == 1 else "target 2 bubble pendek pelan (pisah ||)"
        return (
            f"[Arahan internal: Mode tengah malam ({curr_dt.strftime('%H:%M')} WITA), nada pelan lembut agak ngantuk, "
            f"{bubble_part}. Kondisi malam ini (JANGAN diumbar duluan, pakai HANYA jika ditanya kenapa belum tidur/nyambung): "
            f"{cond_desc}.{intimacy_note}]",
            changed,
        )

    target = roll_bubble_target(text_clean)
    if target == 1:
        return (
            f"[Arahan internal: balas 1 bubble singkat natural (tanpa ||), atau 1 bubble mengalir jika curhat/teknis.{intimacy_note}]",
            changed,
        )
    return (
        f"[Arahan internal: target {target} bubble pendek (pisah ||), atau 1 bubble mengalir jika curhat/teknis.{intimacy_note}]",
        changed,
    )


def build_inbound_directive(user_text: str, now_ts: float | None = None) -> str:
    """Evaluate inbound Telegram message against sensor_state.json and persist state changes."""
    ts = float(now_ts) if now_ts is not None else dt.datetime.now(TZ).timestamp()
    state = load_state()
    last_user_ts = get_last_real_user_message_ts()
    directive, changed = evaluate_inbound_message(state, user_text, ts, last_user_ts=last_user_ts)
    if changed:
        save_state(state)
    return directive


def _parse_msg_timestamp(raw_ts: object) -> float | None:
    if raw_ts is None:
        return None
    if isinstance(raw_ts, (int, float)):
        return float(raw_ts)
    text = str(raw_ts).strip()
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        pass
    try:
        parsed = dt.datetime.fromisoformat(text)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=TZ)
        return parsed.timestamp()
    except Exception:
        return None


def get_last_real_user_message_ts() -> float:
    """Return epoch timestamp of the latest real Telegram message from Nik."""
    if not STATE_DB_PATH.exists():
        return 0.0
    try:
        conn = sqlite3.connect(f"file:{STATE_DB_PATH.as_posix()}?mode=ro", uri=True, timeout=3.0)
        try:
            row = conn.execute(
                """
                SELECT MAX(m.timestamp)
                FROM messages m
                JOIN sessions s ON s.id = m.session_id
                WHERE s.session_key = ?
                  AND m.role = 'user'
                  AND COALESCE(m.content, '') NOT LIKE '[Konteks internal:%'
                  AND COALESCE(m.content, '') NOT LIKE '[Cron delivery:%'
                """,
                (TELEGRAM_SESSION_KEY,),
            ).fetchone()
            if row and row[0] is not None:
                parsed = _parse_msg_timestamp(row[0])
                if parsed is not None:
                    return parsed
        finally:
            conn.close()
    except Exception:
        pass
    return 0.0


def get_recent_proactive_messages(limit: int = 3) -> list[str]:
    """Return latest mirrored Lily proactive messages to prevent repetitive phrasing."""
    if not STATE_DB_PATH.exists():
        return []
    results: list[str] = []
    try:
        conn = sqlite3.connect(f"file:{STATE_DB_PATH.as_posix()}?mode=ro", uri=True, timeout=3.0)
        try:
            rows = conn.execute(
                """
                SELECT m.content
                FROM messages m
                JOIN sessions s ON s.id = m.session_id
                WHERE s.session_key = ?
                  AND m.role = 'user'
                  AND COALESCE(m.content, '') LIKE '[Konteks internal:%'
                ORDER BY m.id DESC
                LIMIT ?
                """,
                (TELEGRAM_SESSION_KEY, limit),
            ).fetchall()
            for (raw,) in rows:
                text = str(raw or "")
                match = re.search(r'duluan ke dia:\s*"(.*?)"\.\s*Jangan', text, re.DOTALL)
                extracted = match.group(1) if match else text
                cleaned = " ".join(extracted.split())[:100]
                if cleaned and not cleaned.startswith("⚠️ Cron"):
                    results.append(cleaned)
        finally:
            conn.close()
    except Exception:
        pass
    return results


def _strip_internal_notes(text: str) -> str:
    """Remove appended internal directive/context markers from a stored message."""
    cleaned = re.sub(r"\[Arahan internal:[^\]]*\]", "", text or "", flags=re.DOTALL)
    cleaned = re.sub(r"\[Konteks internal:[^\]]*\]", "", cleaned, flags=re.DOTALL)
    return " ".join(cleaned.split()).strip()


def get_recent_conversation(limit: int = 5) -> list[tuple[str, str]]:
    """Return last `limit` chronological (role, text) pairs from the Telegram session."""
    if not STATE_DB_PATH.exists():
        return []
    items: list[tuple[str, str]] = []
    try:
        conn = sqlite3.connect(f"file:{STATE_DB_PATH.as_posix()}?mode=ro", uri=True, timeout=3.0)
        try:
            rows = conn.execute(
                """
                SELECT m.role, m.content
                FROM messages m
                JOIN sessions s ON s.id = m.session_id
                WHERE s.session_key = ?
                  AND m.role IN ('user', 'assistant')
                  AND COALESCE(m.content, '') NOT LIKE '[Konteks internal:%'
                  AND COALESCE(m.content, '') NOT LIKE '[Cron delivery:%'
                ORDER BY m.id DESC
                LIMIT ?
                """,
                (TELEGRAM_SESSION_KEY, max(1, int(limit)) * 2),
            ).fetchall()
            for role, raw in rows:
                txt = _strip_internal_notes(str(raw or ""))
                if not txt or txt == "[SILENT]":
                    continue
                items.append((str(role), txt[:240]))
                if len(items) >= limit:
                    break
        finally:
            conn.close()
    except Exception:
        pass
    items.reverse()
    return items


def detect_avoid_topics(messages: list[tuple[str, str]] | None = None, limit: int = 10) -> list[str]:
    """Scan recent messages and return recently discussed topic buckets to avoid repeating."""
    msgs = get_recent_conversation(limit=limit) if messages is None else messages[-limit:]
    corpus = " ".join(t.lower() for _, t in msgs)
    if not corpus:
        return []
    found: list[str] = []
    for topic, keywords in TOPIC_KEYWORD_BUCKETS.items():
        if any(re.search(rf"\b{re.escape(kw)}\b", corpus) for kw in keywords):
            found.append(topic)
    return sorted(found)


def is_closing_conversation(messages: list[tuple[str, str]]) -> bool:
    """Return True if the tail of recent conversation sounds finished or busy."""
    tail_text = " ".join(t.lower() for _, t in (messages or [])[-2:])
    if not tail_text:
        return False
    return any(kw in tail_text for kw in CLOSING_OR_BUSY_KEYWORDS)


def has_unanswered_initiative(state: dict, last_user_ts: float) -> bool:
    """Return True if a prior proactive/follow-up/delayed chat has not yet received a reply."""
    if state.get("pending_proactive_ts") is not None:
        return True
    last_init = state.get("last_initiative_ts")
    if last_init is not None and float(last_user_ts) <= float(last_init):
        return True
    return False


def record_initiative_sent(state: dict, now_ts: float) -> None:
    """Record timestamp of latest organic initiative so anti-spam guard holds until user replies."""
    state["last_initiative_ts"] = float(now_ts)


def pick_anti_obsession_theme(
    state: dict,
    now_ts: float,
    avoid_topics: list[str] | None = None,
    *,
    extra_general: list[tuple[str, str]] | None = None,
) -> tuple[str, str]:
    """Select an anti-obsession random theme with shuffle bag (last 6) and 48h hobby cooldown."""
    avoid_set = set(avoid_topics or [])
    recent_themes = list(state.get("recent_random_themes") or [])[-6:]
    hobby_last = dict(state.get("hobby_theme_last_ts") or {})

    general_pool = [(t[0], t[1], None) for t in RANDOM_THEME_CATEGORIES["general"]]
    if extra_general:
        general_pool.extend((t[0], t[1], None) for t in extra_general)
    conv_pool = [(t[0], t[1], None) for t in RANDOM_THEME_CATEGORIES["conversational"]]
    lily_pool = list(RANDOM_THEME_CATEGORIES["lily_world"])

    avail_general = [t for t in general_pool if t[0] not in recent_themes]
    avail_conv = [t for t in conv_pool if t[0] not in recent_themes]
    avail_lily = [
        t
        for t in lily_pool
        if t[0] not in recent_themes
        and t[2] not in avoid_set
        and (
            t[0] not in hobby_last
            or (float(now_ts) - float(hobby_last[t[0]])) >= HOBBY_COOLDOWN_SECONDS
        )
    ]

    weighted_cats: list[tuple[str, list[tuple[str, str, str | None]], int]] = []
    if avail_general:
        weighted_cats.append(("general", avail_general, 55))
    if avail_conv:
        weighted_cats.append(("conversational", avail_conv, 25))
    if avail_lily:
        weighted_cats.append(("lily_world", avail_lily, 20))

    if not weighted_cats:
        chosen_cat = "general"
        chosen = random.choice(general_pool)
    else:
        cats = [c[0] for c in weighted_cats]
        pools = {c[0]: c[1] for c in weighted_cats}
        weights = [c[2] for c in weighted_cats]
        chosen_cat = random.choices(cats, weights=weights, k=1)[0]
        chosen = random.choice(pools[chosen_cat])

    theme_id, theme_desc, _ = chosen
    recent_themes.append(theme_id)
    state["recent_random_themes"] = recent_themes[-6:]
    state["last_random_theme"] = theme_id
    if chosen_cat == "lily_world":
        hobby_last[theme_id] = float(now_ts)
        state["hobby_theme_last_ts"] = hobby_last
    return theme_id, theme_desc


def maybe_schedule_delayed_thought(
    reply_text: str,
    now_ts: float | None = None,
    *,
    force_roll: float | None = None,
    skip_schedule: bool = False,
) -> bool:
    """Occasionally (15%, max 2/day) queue a 2-5m organic follow-up thought after a normal reply."""
    text = (reply_text or "").strip()
    if not text or text == "[SILENT]" or text.startswith(("⚠️", "✓", "✗")):
        return False
    if text in COLD_REPLIES:
        return False

    ts = float(now_ts) if now_ts is not None else dt.datetime.now(TZ).timestamp()
    curr_dt = dt.datetime.fromtimestamp(ts, tz=TZ)
    if not is_in_awake_window(curr_dt):
        return False

    state = load_state()
    if is_sulking_active(state, ts) or int(state.get("ai_accuse_streak") or 0) > 0:
        return False

    last_user_ts = get_last_real_user_message_ts()
    if has_unanswered_initiative(state, last_user_ts):
        return False

    today = curr_dt.strftime("%Y-%m-%d")
    if state.get("delayed_thought_date") != today:
        state["delayed_thought_date"] = today
        state["delayed_thought_count"] = 0

    if int(state.get("delayed_thought_count") or 0) >= 2:
        return False
    if is_on_cooldown(state, "delayed_thought", 120, ts):
        return False

    recent = get_recent_conversation(limit=4)
    if recent and is_closing_conversation(recent):
        return False

    roll = force_roll if force_roll is not None else random.random()
    if roll >= 0.15:
        return False

    delay_sec = random.randint(120, 300)
    state["delayed_thought_anchor_ts"] = float(ts)
    state["delayed_thought_count"] = int(state.get("delayed_thought_count") or 0) + 1
    set_cooldown(state, "delayed_thought", ts)
    save_state(state)

    if skip_schedule:
        return True

    try:
        os.environ.setdefault("HERMES_HOME", str(HERMES_HOME))
        os.environ.setdefault("HERMES_DISABLE_LAZY_INSTALLS", "true")
        repo_root = str(HERMES_HOME / "hermes-agent")
        if repo_root not in sys.path:
            sys.path.insert(0, repo_root)
        from cron.jobs import list_jobs, remove_job
        from cron.scheduler import create_job_with_scheduler_registration

        job_name = "Pikiran Susulan Lily"
        for job in list_jobs(include_disabled=True):
            if job.get("name") == job_name:
                remove_job(job["id"])

        run_at = (curr_dt + dt.timedelta(seconds=delay_sec)).isoformat()
        create_job_with_scheduler_registration(
            prompt=(
                "Kirim 1 bubble pendek sebagai pikiran susulan yang baru terpikir setelah chat terakhir "
                "(misal 'eh baru kepikiran...' atau 'oh iya...'), tetap nyambung natural dengan RECENT_CHAT "
                "dan patuhi AVOID_TOPICS."
            ),
            schedule=run_at,
            name=job_name,
            repeat=1,
            script="sensor_delayed_thought.py",
            deliver="telegram:5617508091",
            origin={
                "platform": "telegram",
                "chat_id": "5617508091",
                "chat_name": "kontak",
                "user_id": "5617508091",
            },
            attach_to_session=True,
            wrap_response=False,
        )
    except Exception:
        return False
    return True


def map_wmo_code(code: int) -> tuple[str, str]:
    if code == 0:
        return ("clear", "cerah")
    if 1 <= code <= 3:
        return ("cloudy", "berawan")
    if code in (45, 48):
        return ("fog", "berkabut")
    if 51 <= code <= 57:
        return ("drizzle", "gerimis")
    if (61 <= code <= 67) or (80 <= code <= 82):
        return ("rain", "hujan")
    if 95 <= code <= 99:
        return ("thunderstorm", "hujan badai petir")
    return ("unknown", "tidak menentu")


def get_weather() -> dict:
    fallback = {
        "ok": False,
        "city": "Banjarmasin",
        "temp_c": None,
        "group": "unknown",
        "label": "tidak diketahui",
        "summary": "data cuaca tidak tersedia",
    }
    url = (
        "https://api.open-meteo.com/v1/forecast"
        f"?latitude={BANJARMASIN_LAT}&longitude={BANJARMASIN_LON}"
        "&current=temperature_2m,weather_code"
        "&timezone=Asia%2FMakassar"
    )
    try:
        with urllib.request.urlopen(url, timeout=6) as resp:
            if resp.status != 200:
                return fallback
            data = json.loads(resp.read().decode("utf-8"))
        current = data.get("current") or {}
        temp = current.get("temperature_2m")
        temp_c = round(float(temp)) if temp is not None else None
        code = int(current.get("weather_code", -1))
        group, label = map_wmo_code(code)
        temp_part = f", {temp_c}°C" if temp_c is not None else ""
        return {
            "ok": True,
            "city": "Banjarmasin",
            "temp_c": temp_c,
            "group": group,
            "label": label,
            "summary": f"{label}{temp_part}",
        }
    except Exception:
        return fallback


def detect_pc_activity() -> dict:
    """Inspect active Windows processes in a single PowerShell JSON call."""
    ps_script = (
        "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; "
        "Get-Process -ErrorAction SilentlyContinue | "
        "Where-Object { $_.MainWindowTitle -ne '' -or $_.Path } | "
        "Select-Object @{N='name';E={$_.ProcessName}}, "
        "@{N='title';E={$_.MainWindowTitle}}, "
        "@{N='path';E={$_.Path}} | ConvertTo-Json -Compress"
    )
    try:
        proc = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", ps_script],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=10,
        )
        if proc.returncode != 0 or not proc.stdout.strip():
            return {"drawing_app": None, "gaming_app": None}
        raw = json.loads(proc.stdout)
        items = raw if isinstance(raw, list) else [raw]
    except Exception:
        return {"drawing_app": None, "gaming_app": None}

    drawing_app = None
    gaming_app = None

    for item in items:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "")
        title = str(item.get("title") or "")
        path = str(item.get("path") or "")
        lower_name = name.lower()
        lower_path = path.lower()

        if not drawing_app and lower_name in DRAWING_PROCESSES:
            drawing_app = name

        if not gaming_app and not any(ex in lower_name for ex in EXCLUDED_GAME_KEYWORDS):
            explicit = lower_name in GAMING_PROCESSES
            path_game = bool(title) and any(kw in lower_path for kw in GAMING_PATH_KEYWORDS)
            if explicit or path_game:
                gaming_app = f"{name} ({title[:40]})" if title else name

    return {"drawing_app": drawing_app, "gaming_app": gaming_app}


def is_on_cooldown(state: dict, key: str, minutes: int, now_ts: float) -> bool:
    last_ts = float(state.get("cooldowns", {}).get(key, 0) or 0)
    return (now_ts - last_ts) < minutes * 60


def set_cooldown(state: dict, key: str, now_ts: float) -> None:
    state.setdefault("cooldowns", {})[key] = now_ts
