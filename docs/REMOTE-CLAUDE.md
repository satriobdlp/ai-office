# Kerja serius: remote ke VPS lewat Claude app / Claude Desktop

Karyawan AI (23 agen) berjalan sendiri di VPS dan Anda ajak ngobrol lewat Telegram (manajer N.A.T.A.).
Untuk pekerjaan berat yang ingin Anda arahkan langsung (mengubah kode, merapikan SOP massal, investigasi),
jalankan **Claude Code** di VPS pada folder proyek ini, lalu sambungkan dari HP/desktop dengan **Remote Control**.
Claude Code tersebut melihat folder yang sama: `vault/` (keputusan, SOP, notulen), `agents/`, dan kode.

## Sekali pasang di VPS
```bash
npm install -g @anthropic-ai/claude-code
cd /opt/karyawan-ai
claude          # lalu ketik /login, masuk dengan akun claude.ai Anda
```
## Setiap kali butuh
```bash
tmux new -s claude          # agar tetap hidup saat SSH ditutup
cd /opt/karyawan-ai && claude remote-control
```
Buka sesi dari aplikasi Claude (HP) atau claude.ai/code; terminal juga menampilkan URL & QR code.

Catatan (dari dokumentasi Claude Code, cek terbaru di https://code.claude.com/docs/en/remote-control):
- Remote Control butuh paket Pro, Max, Team, atau Enterprise; **API key tidak didukung**. Di Team/Enterprise,
  Owner harus mengaktifkan toggle Remote Control di pengaturan admin Claude Code.
- Prosesnya tetap berjalan di VPS; file dan perintah dijalankan di VPS.
- Ini terpisah dari agen-agen Telegram: Claude Code adalah "Anda + Claude" yang bekerja di folder yang sama.
  Keputusan yang Anda ambil di sana catat ke `vault/Keputusan/` agar agen ikut.
