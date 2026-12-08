# Pemetaan PRD N.A.T.A. ke implementasi (jujur)

Status: **Ada** = diimplementasi dan diuji otomatis · **Sebagian** = ada kerangka, belum lengkap ·
**Belum** = tidak diimplementasi (butuh keputusan/akun/integrasi Anda).

| Bagian PRD | Status | Keterangan |
|---|---|---|
| 1.4 Larangan global (tanpa visual/desain/video) | Ada | Aturan di prompt semua agen + `tulis_file` menolak ekstensi gambar/video. Tidak ada jaminan 100% terhadap lampiran yang dibuat lewat jalur lain; tidak ada tool pembuat visual. |
| 2.1 Model kendali (orkestrator -> kepala -> sub) | Ada | `core/org.py`; delegasi hanya ke bawahan, lintas divisi lewat artefak + N.A.T.A.; kedalaman maks. 2. |
| 2.2 Estafet dan paralel | Sebagian | Estafet per status case ditegakkan. Paralelisme bergantung pada N.A.T.A. mendelegasikan beberapa kepala; belum ada eksekusi paralel otomatis. |
| 2.3 Status pekerjaan | Ada | INTAKE ... CLOSED + sisi (REWORK dll.) di `core/workflow.py`; perpindahan hanya jika syarat artefak terpenuhi. |
| 2.4 Kontrak komunikasi/artefak | Ada | 22 tipe artefak, pemilik tunggal, versi otomatis, bukti atau asumsi wajib, keyakinan, dedupe, supersede. |
| 2.5 Kriteria penerimaan per gerbang | Sebagian | Syarat yang bisa diperiksa mesin (artefak wajib, versi, anggaran) ada; penilaian mutu isi dilakukan agen peninjau (kepala/N.A.T.A.), bukan kode. |
| 3.x 22 agen + spesifikasi | Sebagian | Semua 23 agen ada dengan SOUL, skill, alat per peran, yurisdiksi. Isi SOUL diturunkan dari PRD yang saya baca; perlu Anda telaah dan perkaya dengan SOP nyata. |
| 4.1 Arsitektur referensi / 4.2 stack | Belum | Memakai stack yang sudah kita bangun (Python, SQLite, 9Router, Telegram), bukan stack yang direkomendasikan PRD. |
| 4.3 Model data minimum | Sebagian | `cases`, `artifacts`, `case_gates`, `case_log`; tidak ada entitas klien/anggaran/kampanye penuh. |
| 4.4 Kontrak prompt | Sebagian | Aturan umum + kontrak-artefak sebagai skill bersama; belum ada evaluasi prompt. |
| 4.5 Nonfungsional | Sebagian | Audit log, backup, health check. Tidak ada uji beban/SLA. |
| Multi-tenant (isolasi per klien) | Belum | Satu instalasi = satu tim. Untuk banyak klien, jalankan instalasi terpisah. |
| 5.1 Anti-halusinasi | Sebagian | Bukti/asumsi wajib, keyakinan ber-ambang, data luar diberi label tidak tepercaya. Verifikasi kebenaran fakta tidak otomatis. |
| 5.2 Keamanan operasional | Sebagian | Sandbox file, anti-SSRF, shell hanya agen infra dan wajib persetujuan, token tim lihat-saja. Manajemen rahasia/kredensial per klien belum. |
| 5.3 Human-in-the-loop | Ada | Gerbang `strategi` dan `aktivasi` (terikat versi, anggaran, 14 hari); persetujuan via Telegram dan dashboard. |
| 6 KPI | Sebagian | Angka operasional (aksi, token, agen aktif, tugas, rapat) tampil di Kantor HQ. KPI bisnis klien (CPL, ROAS, lead) belum dikumpulkan otomatis. |
| Memori & konteks (tambahan owner) | Ada | Vault Obsidian + briefing wajib sebelum kerja; SOP terindeks dengan draf & persetujuan; pelajaran & keputusan tercatat. |
| Operasi harian (tambahan owner) | Ada | Manajer tanpa alat coding, daftar tugas, pesan antaragen, pengawas macet/crash, rapat 04.30 & 21.00 via Telegram dua arah. |
| Integrasi iklan/CRM/analitik/server | Belum | Hanya Google Sheets (Apps Script) dan `http_get`. Agen "mengerjakan" lewat dokumen/artefak, bukan menjalankan iklan atau deploy sungguhan. |

## Belum diuji di dunia nyata
Mutu keluaran 23 agen dengan model sungguhan lewat 9Router, bot Telegram, dan VPS. Tes otomatis memakai LLM tiruan
untuk memverifikasi mekanisme (alur, kontrak, gerbang, privasi), bukan kualitas strategi yang dihasilkan.
