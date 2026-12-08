---
name: kontrak-artefak
description: Kontrak serah-terima artefak antaragen: bidang wajib, bukti, versi, tinjauan, dan eskalasi. Dipakai semua agen.
---
# Kontrak artefak

## Bidang `serahkan_artefak`
- `case_id`, `tipe` (HANYA tipe milik Anda), `ringkasan` (maks 400 karakter), `isi` (lengkap, min. 40 karakter).
- `bukti`: daftar teks "sumber | waktu pengambilan | cakupan izin". `asumsi`: daftar asumsi berlabel. Minimal salah satu wajib ada.
- `keyakinan` 0..1: >= 0.8 wajib ada bukti; < 0.5 dieskalasi ke manusia dan tidak bisa diterima peninjau.
- `klasifikasi`: public | internal | confidential | restricted.
- `input_artefak`: ID artefak yang dipakai. `tujuan_id`: ID tujuan/KPI bila ada.
- Khusus `reliability_report`: `temuan_kritis_terbuka` (angka). Temuan kritis > 0 memblokir validasi rilis.

## Versi dan tinjauan
- Versi diberi sistem (1.0.0, 1.1.0, ...). Versi baru menggantikan yang lama; isi yang sama persis tidak dibuat ulang.
- Hasil sub-agen ditinjau kepala divisinya; paket kepala divisi ditinjau N.A.T.A. Status: submitted -> accepted | returned.
- Dikembalikan = baca alasan di `baca_artefak`, perbaiki, serahkan versi baru. Jangan berdebat dengan menimpa pekerjaan orang lain.
- Revisi artefak yang sudah mendapat persetujuan manusia membatalkan persetujuan itu dan mengembalikan case ke gerbang.

## Fase
Sistem menolak penyerahan di luar fase (mis. kode sebelum spesifikasi diterima). Pesan galat menyebut status yang diizinkan; laporkan ke atasan, jangan memaksa.
