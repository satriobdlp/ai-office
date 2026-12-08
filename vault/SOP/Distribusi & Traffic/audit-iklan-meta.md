---
name: audit-iklan-meta
description: Audit akun/kampanye Meta Ads yang performanya turun ("boncos") — urutan cek dari tracking sampai kreatif, berbasis data asli.
status: aktif
divisi: [distribusi, data]
tags: [sop, iklan, meta]
---
# Audit iklan Meta (kenapa boncos)

> [!warning] Ambil angka dari sumber asli (Ads Manager / ekspor / Sheets resmi) dan tulis waktu pengambilannya. Jangan memakai angka dari ingatan atau rapat lalu.

1. **Definisikan "boncos"** dengan angka: CPL/CPA/ROAS sekarang vs target di [[Keputusan]] atau `goal_tree` case. Periode pembanding sama panjang (mis. 7 hari vs 7 hari sebelumnya).
2. **Cek tracking dulu** (paling sering penyebabnya): event konversi masih tercatat? Bandingkan jumlah konversi di Meta vs CRM/Sheets lead. Selisih > 20% → jalankan SOP `cek-tracking-form` dan berhenti di sini sampai beres.
3. **Pecah per level**: kampanye → ad set → iklan. Cari yang paling banyak menyerap biaya dengan hasil terburuk (urutkan biaya desc).
4. **Diagnosa per metrik** (tulis angka masing-masing):
   - CPM naik → persaingan/audiens sempit/musim.
   - CTR turun → kelelahan kreatif (frekuensi > 3) atau pesan tidak relevan.
   - CTR normal tapi konversi turun → masalah halaman/form/penawaran (serahkan ke Funnel lewat Manajer).
5. **Cek perubahan terakhir**: siapa mengubah apa, kapan (riwayat perubahan akun). Perubahan besar mereset fase pembelajaran.
6. **Rekomendasi** maks 3, masing-masing: tindakan, alasan berbasis angka, perkiraan dampak, risiko. Perubahan anggaran/aktivasi = **butuh persetujuan owner**.
7. Laporkan ke kepala divisi: ringkasan 3 baris + tabel angka + sumber. Bila menemukan pola baru → `catat_pelajaran`.

Larangan: tidak membuat materi visual iklan; kreatif baru ditulis sebagai brief teks.
