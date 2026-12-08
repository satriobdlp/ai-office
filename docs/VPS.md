# Panduan VPS

## 1. Memilih VPS (Anda belum punya)

Model AI berjalan di penyedia model lewat 9Router, bukan di VPS Anda. Jadi VPS hanya menjalankan
aplikasi Python, 9Router (Node.js), dan Caddy. Itu ringan.

| Hal | Rekomendasi |
|---|---|
| OS | Ubuntu 24.04 LTS (22.04 juga bisa) |
| CPU / RAM | 2 vCPU / 2 GB minimum, **4 GB lebih nyaman** (9Router + 3 agen + dashboard) |
| Disk | 40 GB SSD/NVMe |
| Lokasi | Singapura atau Indonesia (latensi ke Telegram dan penyedia model lebih baik) |
| Jaringan | IPv4 publik, bandwidth tidak dibatasi ketat |
| Akses | root + SSH key, snapshot/backup VPS tersedia |
| Virtualisasi | KVM (hindari OpenVZ/LXC lama karena Docker bisa bermasalah) |

Checklist sebelum membayar: ada snapshot/backup, bisa upgrade RAM tanpa pindah, dan penyedia bisa
dihubungi bila server bermasalah. Harga dan promo berubah-ubah, jadi bandingkan langsung di situs
penyedia pada saat Anda membeli. Saya tidak mencantumkan harga karena tidak bisa memverifikasinya dari sini.

Domain: **disarankan**. Dengan domain, dashboard dan Kantor Virtual bisa dibuka dari mana saja lewat HTTPS,
dan link lihat-saja untuk tim bisa dipakai. Tanpa domain, dashboard hanya bisa diakses lewat SSH tunnel
(link tim tidak bisa dipakai). Subdomain gratis dari layanan DNS dinamis (misalnya DuckDNS) juga cukup
untuk HTTPS otomatis Caddy selama mengarah ke IP VPS.

## 2. Menyiapkan server

```bash
# dari komputer Anda
ssh root@IP_VPS
# di VPS: ambil proyek (salah satu)
#   a) unggah karyawan-ai.zip dengan scp lalu: apt-get install -y unzip && unzip karyawan-ai.zip
#   b) git clone jika Anda menyimpannya di repo privat
cd karyawan-ai
sudo bash deploy/setup-vps.sh
```
Skrip memasang Docker, firewall (hanya SSH, 80, 443), fail2ban, update keamanan otomatis, swap bila RAM kecil,
dan membuat user `deploy`. Ikuti pesan akhirnya: login sebagai `deploy` dengan SSH key, lalu matikan login
password dan root.

Pindahkan folder proyek ke home user `deploy` (`mv /root/karyawan-ai /home/deploy/ && chown -R deploy: /home/deploy/karyawan-ai`)
dan lanjutkan sebagai `deploy`.

## 3. Deploy aplikasi

```bash
cd ~/karyawan-ai
cp .env.example .env
nano .env
```
Isi minimal:

| Variabel | Isi |
|---|---|
| `NINEROUTER_DASHBOARD_PASSWORD` | password kuat baru untuk dashboard 9Router (bukan 123456) |
| `NINEROUTER_JWT_SECRET` | string acak: `openssl rand -hex 32` |
| `NINEROUTER_API_KEY` | diisi setelah langkah 4 |
| `DASHBOARD_PASSWORD` | password dashboard karyawan AI |
| `DASHBOARD_SECRET` | string acak: `openssl rand -hex 32` |
| `OFFICE_VIEW_TOKEN` | `python3 -c "import secrets;print(secrets.token_urlsafe(24))"` |
| `TELEGRAM_TOKEN_NATA`, `MODEL_ORCH/HEAD/SUB` (opsional), `TELEGRAM_ALLOWED_IDS` | dari @BotFather dan perintah `/id` |
| `ANTHROPIC_API_KEY` / `GEMINI_API_KEY` / `OPENAI_API_KEY` | opsional, bila model langsung tanpa 9Router (docs/MODEL.md) |
| `RAPAT_PAGI`, `RAPAT_MALAM` | bawaan 04.30 & 21.00 WIB |
| `DOMAIN` | mis. `kantor.contoh.id` (bila punya) |
| `DASHBOARD_COOKIE_SECURE` | `1` jika memakai domain/HTTPS |

Jalankan:
```bash
# dengan domain (HTTPS otomatis, arahkan A record domain ke IP VPS lebih dulu)
docker compose --profile web up -d --build
# tanpa domain
docker compose up -d --build
docker compose ps          # semua harus Up / healthy
docker compose logs -f app
```

Setelah jalan: isi `vault/Konteks/_Inti.md` (profil perusahaan & klien) lalu sambungkan vault ke Obsidian Anda
(`docs/OBSIDIAN.md`). Uji rapat: kirim `/rapat pagi` ke bot N.A.T.A.

## 4. Konfigurasi 9Router (sekali di awal)

Dashboard 9Router sengaja tidak dibuka ke internet. Akses sementara lewat SSH tunnel dengan menambahkan
`ports: ["127.0.0.1:20128:20128"]` pada layanan `ninerouter` di `docker-compose.yml`, lalu:
```bash
docker compose up -d ninerouter
# dari komputer Anda:
ssh -L 20128:127.0.0.1:20128 deploy@IP_VPS
# buka http://localhost:20128/dashboard di browser Anda
```
1. Login dengan `NINEROUTER_DASHBOARD_PASSWORD`.
2. **Providers**: hubungkan penyedia model Anda (lebih mudah dengan API key; login OAuth di server remote
   butuh `BASE_URL` yang benar dan lebih rumit).
3. **Combos**: buat combo `karyawan-ai` berisi urutan model utama, cadangan, murah.
4. **API Keys**: buat key, tempel ke `NINEROUTER_API_KEY` di `.env`.
5. `docker compose up -d app` lalu cek: `docker compose exec app python run.py check` harus "Koneksi : OK".
6. Hapus baris `ports` tadi bila tidak dipakai lagi, lalu `docker compose up -d ninerouter`.

## 5. Telegram dan Kantor Virtual

- Kirim `/id` ke tiap bot, isi `TELEGRAM_ALLOWED_IDS`, `docker compose up -d app`.
- Pemilik: `https://DOMAIN/office` (perlu login). Tim: `https://DOMAIN/office/v/<OFFICE_VIEW_TOKEN>`.
- Link tim menampilkan hanya status umum ("Membaca Google Sheets", "Menunggu persetujuan atasan").
  Isi pesan, argumen tool, dan jawaban agen **tidak** dikirim ke mode lihat-saja. Untuk mencabut akses
  tim, ganti `OFFICE_VIEW_TOKEN` lalu restart.

## 6. Backup, pemantauan, pembaruan

```bash
bash deploy/install-cron.sh        # backup harian 02:30 WIB, simpan 14 terakhir di ./backups
```
- Backup berisi database (riwayat, fakta memori, audit), `MEMORY.md`, skills, dan workspace. **Salin
  `backups/` ke tempat di luar VPS** secara berkala; backup di server yang sama tidak menolong bila server hilang.
- Pemantauan: `https://DOMAIN/healthz` bisa dipasang di layanan uptime monitor gratis. Docker juga me-restart
  container yang gagal healthcheck.
- Update aplikasi: unggah versi baru, `docker compose up -d --build`. Data aman karena ada di `./data` dan `./agents`.
- Pulihkan: hentikan app, ekstrak tar.gz ke folder proyek (`karyawan.db` -> `data/karyawan.db`, folder `agents/` ke `agents/`).

## 7. Keamanan: ringkasan dan batas

- Hanya 80/443 (dan SSH) yang terbuka. 9Router tidak punya port publik.
- Container aplikasi berjalan sebagai root di dalam container (file bind-mount milik root di host).
  Untuk hardening lanjutan, jalankan dengan user khusus; saya tidak mengaktifkannya default karena
  bergantung pada UID user di VPS Anda.
- Satu VPS, satu proses: jika VPS mati, semua karyawan berhenti sampai server hidup lagi (Docker auto-restart
  setelah reboot). Tidak ada failover otomatis.
- Skrip `setup-vps.sh` dan `docker-compose.yml` sudah diperiksa sintaks, tetapi belum dijalankan di VPS
  sungguhan. Jalankan langkah demi langkah dan baca log bila ada yang gagal.
