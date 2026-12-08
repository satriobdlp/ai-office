---
title: Virtual Office
emoji: 🏢
colorFrom: blue
colorTo: indigo
sdk: docker
app_port: 7860
pinned: false
---

# Karyawan AI — Virtual Office

Platform karyawan AI buatan sendiri (gaya OpenClaw/Hermes). Struktur mengikuti **PRD N.A.T.A.**: 1 manajer/orkestrator
(**N.A.T.A.**), 5 divisi (Strategi, Data, Infra, Funnel, Distribusi) dengan 5 kepala dan 17 sub-agen (23 agen).
Anda cukup ngobrol dengan satu "manajer" di **Telegram**; tim dipantau di **Kantor Virtual 3D**; semua konteks
tersimpan di **vault Obsidian**. Model lewat **9Router** atau langsung ke **Claude / Gemini / GPT**.

## Cara kerjanya sehari-hari
1. **Obsidian = otak bersama.** Keputusan, konteks klien, SOP, pelajaran, notulen rapat ada di `vault/`.
   Sebelum setiap tugas, sistem membacakan konteks inti, keputusan yang berlaku, catatan terkait, pesan masuk,
   dan error terakhir agen (ditegakkan kode). Agen diwajibkan mengecek data asli, bukan mengandalkan ingatan. → `docs/OBSIDIAN.md`
2. **SOP sebagai skill.** Ratusan SOP di `vault/SOP/` diindeks dan dicari; agen tidak improvisasi dari nol.
   Cara kerja bagus → `simpan_skill` (draf), kesalahan → `catat_pelajaran`. Draf berlaku untuk tim setelah disetujui
   N.A.T.A. atau Anda di `/pengetahuan`.
3. **Manajer tidak ngoding.** N.A.T.A. tidak memegang alat file/shell/web (ditolak sistem bila diberi). Tugasnya membagi
   kerja, meneruskan pesan antaragen, mengecek siapa yang macet/crash (pengawas otomatis tiap 2 menit, 0 token),
   dan merapikan daftar tugas.
4. **Rapat subuh (04.30) & malam (21.00).** Semua agen lapor 3 baris (kelar · lagi jalan · butuh keputusan Anda),
   disusun dari log & tugas masing-masing. N.A.T.A. merangkum (pagi: jadwal + prioritas + deadline; malam: rekap +
   usulan prioritas besok) → Telegram + `vault/Rapat/`. Di kantor 3D semua agen berjalan ke ruang rapat.
5. **Telegram dua arah.** Balas laporan rapat atau kirim pesan biasa ("besok prioritaskan A", "cek iklan X kenapa boncos")
   → masuk ke N.A.T.A., dikerjakan, jawaban kembali ke Telegram. Perintah: `/status` `/tugas` `/rapat pagi|malam` `/pending` `/reset`.
   Kerja serius: remote ke VPS lewat Claude app/Desktop → `docs/REMOTE-CLAUDE.md`.
6. **Kantor 3D hanyalah jendela.** Log kerja agen dibaca live (SSE) dan diubah jadi animasi Three.js di browser (0 token):
   ngoding = duduk mengetik dengan layar kode; cek iklan = layar dashboard iklan; selesai = ngopi, santai di sofa,
   makan pizza di bean bag, atau main dengan **Mochi** si kucing kantor. Menunggu persetujuan = antre di Meja Owner.
   Putar 360°, zoom, mode terang/gelap/otomatis, panel statistik, backlog, cron, dan kartu agen.

## Jalur cepat ke VPS
Baca **`docs/VPS.md`**. Ringkasnya:
```bash
sudo bash deploy/setup-vps.sh            # sekali, di VPS baru
cp .env.example .env && nano .env        # password, token Telegram, kunci model, domain
docker compose --profile web up -d --build
bash deploy/install-cron.sh              # backup harian (DB + agen + vault)
```

## Coba di lokal (Python 3.11+)
```bash
python -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
cp .env.example .env
python run.py check          # penyedia model, vault, ringkasan 23 agen
python tests/smoke_test.py   # 36 tes offline
python tools/demo_office.py  # demo kantor 3D tanpa model/Telegram (lihat alamat yang tercetak)
python run.py serve          # Telegram + jadwal + dashboard di http://127.0.0.1:8800
```

## Halaman dashboard
`/office` Kantor Virtual HQ · `/office/v/<OFFICE_VIEW_TOKEN>` versi tim (lihat-saja, tanpa isi pesan & judul tugas) ·
`/office/board` papan ringan tanpa WebGL · `/cases` case & artefak · `/approvals` persetujuan · `/pengetahuan` vault & usulan SOP ·
`/a/<agen>` obrolan · `/audit`.

## Struktur
```
agents/<slug>/   23 agen: config.yaml, SOUL.md, MEMORY.md, skills/   (dibuat dari core/org.py via tools/gen_agents.py)
vault/           Obsidian: Konteks, Keputusan, SOP (+_draf), Pelajaran, Rapat, Log, Klien
skills_shared/   skill platform + obsidian-markdown/bases/json-canvas (kepano, MIT)
core/            agent, llm (multi-penyedia), vault, skills, tasks, rapat, workflow (case/artefak/gerbang), runtime, scheduler, events
channels/        Telegram          dashboard/  web + Kantor 3D (static/office.js, Three.js r159)
tools/           gen_agents, demo_office, backup          docs/  VPS, OBSIDIAN, MODEL, REMOTE-CLAUDE, ARSITEKTUR, NATA-PRD-MAPPING
```

## Status pengujian (jujur)
Teruji otomatis (36 tes, LLM tiruan): alur case & gerbang, kontrak artefak, delegasi berhierarki, briefing vault
sebelum kerja, pencarian & persetujuan SOP, larangan alat coding untuk manajer, aturan daftar tugas, pesan antaragen
asinkron, pengawas macet, rapat (ringkasan, Telegram, notulen, cadangan bila model mati), balasan Telegram ke rapat,
router model + adaptor Claude/Gemini (server tiruan), pencatatan token, privasi mode tim, keamanan path.
Kantor 3D diperiksa visual di Chromium headless (desktop & HP, terang & gelap, rapat).

**Belum diuji di lingkungan sungguhan:** API Claude/Gemini/GPT/9Router Anda, bot Telegram, Syncthing/Git untuk vault,
dan VPS. Mutu kerja agen bergantung pada model dan isi SOP/konteks yang Anda tulis. Integrasi iklan/CRM belum ada
(lihat `docs/NATA-PRD-MAPPING.md`).
