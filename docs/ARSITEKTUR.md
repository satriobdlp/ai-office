# Arsitektur Karyawan AI

```
 Telegram  ─┐                              ┌─ skills/*.md   (SOP, lazy-load)
 Dashboard ─┼─►  Runtime ─► Agent loop ────┼─ memori        (MEMORY.md + SQLite FTS5)
 Jadwal    ─┘     │            │           ├─ tools         (file, web, sheets, shell...)
                  │            ▼           └─ guardrail     (approval, sandbox, audit)
                  │        LLM client
                  ▼            │
            Antrean            ▼
          persetujuan      9Router  ─►  model utama → cadangan → murah
```

## Alur satu tugas
1. Pesan masuk (Telegram/dashboard/jadwal) -> `Runtime.chat(agen, sesi, teks)`.
2. `Agent.run` menyusun prompt: SOUL.md + aturan umum + memori utama + katalog skill + waktu.
3. Panggil model lewat 9Router. Jika model meminta tool -> eksekusi -> hasil dikembalikan ke model. Ulangi
   sampai selesai atau batas `max_steps`.
4. Tool berlabel *butuh persetujuan* TIDAK dijalankan; dibuat permintaan #N dan dikirim ke manusia
   (tombol Telegram / halaman Persetujuan). Setelah disetujui, sistem mengeksekusi lalu agen melanjutkan
   dan melapor.

## Modul
| Modul | File | Fungsi |
|---|---|---|
| Konfigurasi | `core/config.py` | `.env` + `agents/<nama>/config.yaml` |
| LLM | `core/llm.py` | Klien OpenAI-compatible ke 9Router, retry |
| Agent loop | `core/agent.py` | Prompt, tool-calling, riwayat |
| Memori | `core/memory.py` | MEMORY.md + fakta FTS5 + cari riwayat |
| Skills | `core/skills.py` | Katalog + lazy-load SKILL.md |
| Tools | `core/tools.py`, `plugins/` | Alat bawaan + plugin |
| Persetujuan | `core/approval.py` | Antrean human-in-the-loop, atomik |
| Penjadwal | `core/scheduler.py` | Cron per karyawan |
| Channel | `channels/telegram_bot.py` | Telegram per bot per karyawan |
| Dashboard | `dashboard/app.py` | Login, obrolan, persetujuan, memori, audit |

## Guardrail yang sudah tertanam
- Daftar putih Telegram (`allowed_chat_ids`); dashboard wajib password + cookie bertanda tangan + batas percobaan login.
- File hanya di `agents/<nama>/workspace/`; path traversal ditolak.
- `http_get` memblokir IP privat/loopback (anti-SSRF), tanpa redirect otomatis; hasilnya diberi label DATA LUAR.
- Shell: wajib persetujuan, tanpa environment rahasia, timeout 30 detik. Config tidak bisa mencabut kewajiban ini.
- Penulisan Google Sheets: wajib persetujuan; sisi Apps Script memakai whitelist sheet + secret + proteksi formula injection.
- Memori menolak teks yang tampak seperti kredensial.
- Semua tool dan keputusan persetujuan tercatat di tabel `audit`.
- Prompt-injection: aturan umum menyatakan isi file/web/pesan luar adalah data; aksi berdampak tetap lewat persetujuan manusia.

## Menambah karyawan baru
1. Tambahkan entri di `core/org.py` (`AGENTS`, divisi, tipe artefak yang dimiliki).
2. Jalankan `python tools/gen_agents.py` (membuat folder, config, SOUL, skill).
3. Sesuaikan `SOUL.md`/skill, restart: `python run.py serve`.

## Menambah tool baru
Buat `plugins/nama.py` dengan fungsi `register() -> list[Tool]` (contoh: `plugins/gas_sheets.py`), lalu
tambahkan nama tool ke `tools:` di config karyawan yang boleh memakainya. Tandai `requires_approval=True`
untuk tool yang mengubah data atau berdampak keluar.

## Batas yang perlu Anda tahu
- Satu proses melayani satu perusahaan/tim kecil; bukan arsitektur multi-tenant.
- Telegram saat ini hanya memproses teks (belum foto/dokumen/suara).
- Kualitas hasil sangat bergantung pada model di combo 9Router, terutama kemampuan tool calling.
- Riwayat disimpan apa adanya di SQLite lokal; lindungi file `data/karyawan.db` dan backup berkala.

## Tambahan v2: event bus, Kantor Virtual, delegasi
- `core/events.py`: setiap agen melaporkan status (siaga, berpikir, memakai tool, menunggu persetujuan,
  meminta bantuan rekan, membalas Telegram, terkendala). Tiap pesan punya teks **publik** dan **privat**.
- `dashboard/office.py`: stream SSE; `dashboard/office3d.py`: halaman 3D (Three.js) dan papan cadangan. Mode pemilik memakai teks privat; mode tim
  (`/office/v/<token>`) hanya teks publik. Tanpa thread per penonton; maksimal 30 koneksi.
- `Runtime.delegate`: allowlist per agen (`can_delegate_to`), kedalaman maksimal 2 (contextvar), tercatat di audit.
- Hanya status yang disiarkan, bukan isi percakapan: penyaringan dilakukan di server, bukan di browser.

## Tambahan v3: N.A.T.A. (workflow, 23 agen)
- `core/org.py` memuat struktur; `core/workflow.py` mesin case/artefak/gerbang (SQLite: `cases`, `artifacts`,
  `case_gates`, `case_log`); `core/wf_tools.py` tool-nya (`case_*`, `serahkan_artefak`, `tinjau_artefak`, `ajukan_gerbang`).
- Aturan penting ditegakkan di kode: fase submit per tipe artefak, versi otomatis, dedupe hash, supersede,
  eskalasi keyakinan rendah, gerbang terikat versi + anggaran + masa berlaku, fungsi gerbang hanya jalan setelah
  manusia menyetujui (`ctx.approved_by`).
- Event `case` menyiarkan perubahan status; judul case hanya tampil di mode pemilik.
- Tiga tingkat model (`MODEL_ORCH/HEAD/SUB`) lewat Combo 9Router.

## Tambahan v4: vault, SOP, manajer, rapat, multi-model, HQ 3D
| Modul | File | Fungsi |
|---|---|---|
| Model | `core/llm.py` | Router `penyedia:model`, rantai cadangan; adaptor Anthropic native; Gemini/OpenAI/9Router (format OpenAI); `usage` token |
| Vault | `core/vault.py` | Folder Obsidian, indeks FTS5, `briefing()` wajib sebelum kerja, keputusan, log harian |
| SOP | `core/skills.py` | `SkillLibrary` (shared + vault/SOP + draf) terindeks; tampilan per agen (filter divisi, draf milik sendiri) |
| Tim | `core/tasks.py`, `core/team_tools.py` | Daftar tugas (aturan manajer vs agen), kotak pesan antaragen, alat vault/SOP/tugas/pesan/cek_tim |
| Rapat | `core/rapat.py` | Laporan 3 baris dari data, ringkasan manajer, Telegram, notulen vault, animasi ruang rapat |
| Jadwal | `core/scheduler.py` | Rapat subuh/malam, pengawas tiap 2 menit, jadwal per agen; `schedule_list()` untuk panel Cron |
| HQ 3D | `dashboard/static/office.js`, `office.css`, `office3d.py` | Three.js: ruangan, karakter, A*, Mochi, siang/malam; panel statistik/backlog/cron/kartu |

Alur satu tugas sekarang: pesan → `Agent.briefing()` (vault + pesan masuk + error + tugas) → prompt → model →
alat → log aktivitas (DB `activity`, vault `Log/`) → event SSE → animasi di browser.
Mode tim (lihat-saja) hanya menerima teks publik, angka, dan kategori aktivitas; judul tugas & isi rapat disaring server.
