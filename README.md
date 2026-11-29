# Lily AI Companion (Hermes Agent Setup)

Konfigurasi personal, script sensor, dan patch untuk **Lily Grace** — AI companion berbahasa Indonesia di Telegram yang berjalan di atas **Hermes Agent** + gateway lokal **Our Free Model**.

## Fitur Utama

- **Persona & Gaya Chat ([SOUL.md](SOUL.md)):**
  - Identitas **Lily Grace** (*Cozy/Calm* + *Grounded*), mahasiswi Farmasi dan peracik parfum dengan latar belakang cerita yang dijaga natural (*show, don't tell*).
  - Pemisahan bubble Telegram adaptif (`||`) dengan jeda mengetik layaknya manusia dan indikator *typing* berkelanjutan (`patches/hermes-agent-lily.patch`).
  - **Tingkat Keakraban Bertahap (Tahap 1–5):** naik otomatis dari hari aktif dan jumlah chat nyata tanpa mengubah sifat inti Lily Grace.
- **Sensor & Inisiatif Organik (`scripts/`):**
  - **Pola bangun/tidur dinamis (`sensor_lib.py`, `sensor_daily.py`):** menyapa `07:05 WITA` jika malamnya tidak begadang, atau `09:04 WITA` jika ada chat di jam `02:00–04:59 WITA`; jendela sensor PC menyesuaikan otomatis.
  - **Deteksi aktivitas PC & cuaca (`sensor_live.py`, `sensor_daily.py`):** mendeteksi aplikasi gambar (seperti Clip Studio Paint), game, serta perubahan cuaca; dilengkapi anti-obsesi dan anti-template.
  - **Pikiran susulan & mode ngambek tenang (`sensor_delayed_thought.py`, `sensor_lib.py`):** pesan susulan acak 2–5 menit setelah chat normal dan eskalasi jarak/ngambek dewasa yang cepat melunak saat dibujuk.
- **Vision Auto-Routing & Efisiensi Token (`config.example.yaml`, `patches/hermes-agent-lily.patch`):**
  - Chat teks bebas memakai model chat utama/fallback, sementara foto otomatis diarahkan ke rantai model vision (`auxiliary.vision`), dengan alasan jaringan/Telegram lemot yang natural jika semua model vision gagal.
  - Arahan internal sementara tetap dipakai saat turn berjalan tetapi dibersihkan sebelum disimpan permanen ke riwayat sesi (`state.db`), ditambah batas kompresi konteks (`threshold_tokens: 45000`).
- **Windows Standalone Launcher (`gateway-service/`):**
  - `Hermes_Gateway.vbs` dan `Hermes_Gateway.cmd` untuk menjalankan Hermes Gateway secara terpisah di latar belakang Windows.

## Cara Setup / Restore

1. Clone upstream `NousResearch/hermes-agent` pada base commit:
   ```bash
   git clone https://github.com/NousResearch/hermes-agent.git hermes-agent
   cd hermes-agent
   git checkout 04be1bc06ba9fb3a7326679b0036bb65daaeda85
   git apply ../patches/hermes-agent-lily.patch
   ```
2. Salin template konfigurasi lalu isi API key / token Telegram / chat ID milikmu sendiri:
   - `.env.example` → `.env`
   - `config.example.yaml` → `config.yaml`
   - `cron/jobs.example.json` → `cron/jobs.json`
3. Jalankan gateway lewat `gateway-service/Hermes_Gateway.vbs` (sesuaikan path venv jika perlu).

> **Catatan keamanan:** File `.env`, `config.yaml`, `state.db`, `memories/`, log, cache, dan runtime tidak pernah di-commit ke repository ini.
