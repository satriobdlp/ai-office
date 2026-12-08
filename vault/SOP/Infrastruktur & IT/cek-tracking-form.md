---
name: cek-tracking-form
description: Memastikan form/landing page mencatat lead dan event konversi dengan benar (pixel, GA4, CAPI, webhook ke CRM/Sheets).
status: aktif
divisi: [infra, data, funnel, distribusi]
tags: [sop, tracking, form]
---
# Cek tracking form

1. Catat URL halaman, ID form, dan tujuan data (CRM/Sheets) dari [[Konteks/_Inti]] atau catatan klien.
2. **Kirim lead uji** dengan penanda unik (mis. nama `TES-<tanggal>-<inisial>`). Jangan memakai data orang sungguhan.
3. Verifikasi berurutan, catat waktu & hasil tiap langkah:
   - Data masuk ke tujuan (CRM/Sheets) dalam ≤ 2 menit, semua kolom terisi benar.
   - Event konversi muncul di alat pengukuran (Events Manager / GA4 DebugView) dengan nama event yang disepakati.
   - Parameter UTM/sumber ikut tersimpan.
4. Bila salah satu gagal: jelaskan gejala, bukti (tangkapan teks log/respons), dugaan penyebab. Perubahan kode/konfigurasi produksi **butuh persetujuan**.
5. Hapus/tandai lead uji di tujuan data.
6. Laporan: tabel langkah × hasil (✅/❌) + waktu cek. Temuan berulang → `catat_pelajaran`.
