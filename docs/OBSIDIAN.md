# Vault Obsidian: otak bersama tim

Folder `vault/` adalah folder Markdown biasa yang dipakai bersama oleh 23 agen dan Anda.
Buka dengan Obsidian, dan semua keputusan, konteks klien, SOP, pelajaran, dan notulen rapat terlihat di sana.

## Apa yang terjadi otomatis
- **Sebelum setiap tugas**, sistem membacakan ke agen (ditegakkan kode, bukan imbauan):
  `Konteks/_Inti.md` + 5 keputusan terbaru yang berlaku + catatan yang relevan dengan tugas +
  pesan masuk dari rekan + error agen itu 24 jam terakhir + tugas terbukanya.
  Jejak bacaan tercatat di audit (`vault_read`).
- Agen diwajibkan **cek data asli** untuk angka/status terkini (iklan, penjualan, tracking): catatan & ingatan bisa usang.
- Rapat subuh/malam menulis notulen ke `Rapat/`. Tugas selesai, error, insiden pengawas, dan keputusan tercatat di `Log/<tanggal>.md`.

## Isi yang sebaiknya Anda tulis dulu
1. `Konteks/_Inti.md` — profil perusahaan, klien aktif, aturan kerja, istilah. **Ini yang paling berpengaruh.**
2. `Klien/<Nama>.md` — satu catatan per klien (produk, target, akun iklan, kontak PIC tanpa password).
3. `SOP/<Divisi>/<nama>.md` — SOP Anda. Frontmatter minimal:
   ```yaml
   ---
   name: audit-iklan-meta
   description: Kapan SOP ini dipakai (kalimat ini yang dicari agen)
   divisi: [distribusi, data]   # opsional; kosong = semua divisi
   status: aktif
   ---
   ```
   Sudah ada 5 contoh di `vault/SOP/`. Ratusan SOP tidak masalah: agen mencarinya (indeks FTS), tidak dimuat semua.

## Agen belajar setiap hari
- `simpan_skill` → draf di `SOP/_draf/<agen>/`. Langsung dipakai pembuatnya; berlaku untuk tim setelah disetujui
  N.A.T.A. (`setujui_skill`) atau Anda di halaman **/pengetahuan**. Draf yang disetujui pindah ke `SOP/<Divisi>/`,
  versi lama diarsipkan ke `SOP/_arsip/`. Gerbang ini mencegah SOP "teracuni" isi web/dokumen luar.
- `catat_pelajaran` → `Pelajaran/` (cara yang terbukti berhasil atau kesalahan yang jangan diulang).
- `catat_keputusan` → `Keputusan/` (hanya keputusan yang sudah diambil owner/pihak berwenang).

## Sinkron ke Obsidian di laptop/HP
Pilih salah satu:
- **Syncthing (disarankan, real-time, gratis):** pasang Syncthing di VPS dan di laptop/HP, bagikan folder
  `/opt/karyawan-ai/vault`. Buka folder hasil sinkron sebagai vault di Obsidian.
- **Git:** jadikan `vault/` repo privat, cron di VPS `git add -A && git commit -m auto && git push` tiap 10 menit,
  dan pasang plugin *Obsidian Git* di laptop. Perhatikan konflik bila Anda dan agen mengedit file yang sama.
- **Obsidian Sync (berbayar):** butuh aplikasi Obsidian berjalan di server, tidak cocok untuk VPS tanpa layar.

Skill `obsidian-markdown`, `obsidian-bases`, `json-canvas` dari github.com/kepano/obsidian-skills (MIT) sudah
terpasang di `skills_shared/`, sehingga catatan agen memakai properti, `[[wikilink]]`, dan callout yang benar.
