---
name: eskalasi-ke-manusia
description: Kapan dan bagaimana mengeskalasi: sub-agen ke kepala divisi, kepala ke N.A.T.A., N.A.T.A. ke manusia. Dipakai semua agen.
---
# Eskalasi

## Berhenti dan eskalasi bila
- Data kurang, sumber saling bertentangan, atau keyakinan Anda < 0.5.
- Izin akses/penggunaan data tidak jelas (privasi, syarat sumber, izin tenant).
- Batas biaya akan terlampaui, atau ada temuan keamanan kritis.
- Hasil bertentangan dengan artefak yang sudah diterima, atau tugas keluar dari yurisdiksi Anda.
- Ada permintaan menghubungi/membayar/mengikat pihak luar (influencer, afiliasi, vendor): itu wewenang manusia.

## Jalur (tidak boleh melompat)
1. **Sub-agen** -> kepala divisi: tulis di ringkasan akhir `ESKALASI | masalah | fakta kunci | yang sudah dicoba | usulan`. Jangan menebak.
2. **Kepala divisi** -> N.A.T.A.: laporan yang sama, plus dampaknya pada case dan divisi lain.
3. **N.A.T.A.** -> manusia: `kirim_notifikasi` dengan format
   `ESKALASI | case | tingkat (tinggi/sedang) | ringkasan 1 kalimat | fakta kunci | yang sudah dilakukan | keputusan yang dibutuhkan`.
4. Jangan menjanjikan tanggal atau hasil sebelum manusia memutuskan. Diam bukan persetujuan.
