# Menyambungkan 9Router

9Router adalah gateway AI self-hosted: satu endpoint kompatibel OpenAI (`/v1/chat/completions`)
yang meneruskan ke banyak penyedia model dengan fallback otomatis. Karyawan AI hanya bicara ke 9Router,
sehingga model bisa diganti tanpa mengubah kode.

## Langkah
1. Pasang dan jalankan (butuh Node.js):
   ```
   npm install -g 9router
   9router
   ```
   Endpoint lokal bawaan: `http://localhost:20128/v1`.
2. Buka dashboard 9Router, hubungkan penyedia model Anda (API key atau akun).
3. Buat **Combo** bernama `karyawan-ai` berisi urutan model: utama -> cadangan -> murah/gratis.
4. Salin API key dari dashboard 9Router ke `.env`:
   ```
   NINEROUTER_BASE_URL=http://localhost:20128/v1
   NINEROUTER_API_KEY=...
   DEFAULT_MODEL=karyawan-ai
   ```
5. Cek: `python run.py check` harus menampilkan "Koneksi : OK".

## Saran combo
| Tier | Fungsi | Catatan |
|---|---|---|
| 1 | Model utama berkualitas (API key berbayar) | Tool calling harus didukung penuh |
| 2 | Model cadangan penyedia lain | Aktif bila tier 1 kena limit/error |
| 3 | Model murah/gratis | Hanya untuk darurat; kualitas tool calling bisa turun |

## Penting
- **Tool calling**: agen mengandalkan fitur function/tool calling. Pilih model yang mendukungnya
  dengan baik; model lemah akan salah memanggil tool atau mengarang argumen.
- **Akun langganan vs API key**: sebagian setup 9Router memakai akun langganan lewat OAuth. Untuk karyawan AI
  yang bekerja di bisnis, jadikan API key berbayar sebagai tier utama dan periksa ketentuan layanan
  masing-masing penyedia sebelum memakai akun langganan secara otomatis.
- **Satu endpoint = satu titik gagal**: jika 9Router mati, semua karyawan AI berhenti (mereka akan
  membalas "tidak bisa menghubungi model"). Jalankan sebagai service (systemd/pm2/Docker) dengan auto-restart.
- **Keamanan**: biarkan 9Router mendengarkan di localhost. Jangan buka ke internet tanpa autentikasi.
- Beberapa fork 9Router punya password dashboard bawaan. Ganti password default sebelum dipakai.
