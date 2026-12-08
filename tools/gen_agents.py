#!/usr/bin/env python3
"""Buat/ubah folder agen dari core/org.py (sumber tunggal struktur N.A.T.A.).

  python tools/gen_agents.py            # buat yang belum ada (tidak menimpa apa pun)
  python tools/gen_agents.py --force    # tulis ulang config.yaml, SOUL.md, skill format-output (MEMORY.md TIDAK pernah ditimpa)
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core import org  # noqa: E402

KNOW = ["simpan_memori", "cari_memori", "memori_utama_tambah", "memori_utama_ganti", "cari_riwayat",
        "vault_cari", "vault_baca", "vault_catat", "cari_skill", "baca_skill", "simpan_skill", "catat_pelajaran",
        "tugas_daftar", "tugas_tambah", "tugas_ubah", "kirim_pesan", "case_lihat", "baca_artefak", "daftar_artefak"]
COMMON = ["baca_file", "tulis_file", "daftar_file"] + KNOW
EXTRA = {
    "http_get": {"nala", "sadewa", "bagong", "wisang"},
    "sheets_baca": {"nala", "gareng", "sadewa", "nakula", "sanjaya"},
    "jalankan_shell": {"kaca", "sena"},          # selalu butuh persetujuan manusia (dipaksa sistem)
}
STEPS = {"orchestrator": 14, "head": 12, "sub": 8}
MODEL = {"orchestrator": "${MODEL_ORCH}", "head": "${MODEL_HEAD}", "sub": "${MODEL_SUB}"}
ROLE_LABEL = {"orchestrator": "Orkestrator", "head": "Kepala Divisi", "sub": "Sub-agen"}


def tools_for(a: dict) -> list[str]:
    if a["role"] == "orchestrator":   # Manajer: TIDAK memegang alat pengerjaan proyek (file, shell, web, sheets)
        return KNOW + ["catat_keputusan", "cek_tim", "daftar_draf_skill", "setujui_skill", "case_buat", "case_daftar",
                       "case_pindah_status", "ajukan_gerbang", "tinjau_artefak", "delegasi_ke", "kirim_notifikasi"]
    t = list(COMMON)
    if a["role"] == "head":
        t += ["serahkan_artefak", "tinjau_artefak", "delegasi_ke", "kirim_notifikasi", "catat_keputusan"]
    else:
        t += ["serahkan_artefak"]
    for tool, who in EXTRA.items():
        if a["slug"] in who:
            t.append(tool)
    return t


def title_of(a: dict) -> str:
    d = org.DIVISIONS[a["division"]]["name"]
    return f"{a['alias']} — {ROLE_LABEL[a['role']]} {d}" if a["role"] != "orchestrator" else f"{a['alias']} — Orkestrator GoodCircle"


def config_yaml(a: dict) -> str:
    tg = ("telegram:\n  token: ${TELEGRAM_TOKEN_NATA}\n  allowed_chat_ids: ${TELEGRAM_ALLOWED_IDS}\n" if a["role"] == "orchestrator"
          else "telegram:\n  # tanpa token: komunikasi manusia lewat bot N.A.T.A.\n  allowed_chat_ids: ${TELEGRAM_ALLOWED_IDS}\n")
    deleg = org.delegation_targets(a["slug"])
    tools = "\n".join(f"  - {t}" for t in tools_for(a))
    out = f"""# DIBUAT OLEH tools/gen_agents.py dari core/org.py. Ubah struktur di core/org.py, lalu jalankan: python tools/gen_agents.py --force
name: {a['slug']}
title: "{title_of(a)}"
alias: "{a['alias']}"
division: {a['division']}
role: {a['role']}
model: {MODEL[a['role']]}
max_steps: {STEPS[a['role']]}
history_messages: {40 if a['role'] != 'sub' else 30}

tools:
{tools}

# Hierarki: orkestrator -> kepala divisi -> sub-agen. Lintas divisi hanya lewat artefak dan orkestrator.
can_delegate_to: [{', '.join(deleg)}]

office:
  color: "{org.DIVISIONS[a['division']]['color']}"

approval_required: []

{tg}"""
    if a["role"] == "orchestrator":
        out += """
# Rapat subuh & malam diatur di .env (RAPAT_PAGI / RAPAT_MALAM), bukan di sini.
schedules: []
"""
    return out


def soul_md(a: dict) -> str:
    mine = org.owned_types(a["slug"])
    d = org.DIVISIONS[a["division"]]
    owns = "\n".join(f"- `{t}` — {org.ARTIFACT_TYPES[t]['label']}" for t in mine) or "- (tidak memiliki artefak; Anda memiliki status alur kerja dan otorisasi)"
    outputs = "\n".join(f"- {o}" for o in a["output"])
    deleg = org.delegation_targets(a["slug"])
    if a["role"] == "orchestrator":
        who = ("Anda adalah MANAJER/ORKESTRATOR, bukan divisi keenam. Anda satu-satunya pintu dari owner (Telegram) ke seluruh tim, "
               "dan satu-satunya yang boleh memindahkan status case serta mengajukan gerbang persetujuan.\n\n"
               "PERAN MANAJER (ditegakkan sistem): Anda TIDAK mengerjakan proyek agen lain dan tidak memegang alat file/shell/web, agar "
               "tidak bertabrakan dengan pekerjaan tim. Tugas Anda: (1) membagi kerja ke kepala divisi, (2) meneruskan pesan antaragen "
               "(`kirim_pesan`), (3) mengecek siapa yang macet/crash (`cek_tim`), (4) merapikan daftar tugas (`tugas_*`: prioritas, pemilik, tenggat), "
               "(5) memimpin rapat subuh & malam dan menjawab arahan owner, (6) menyetujui draf SOP yang layak (`daftar_draf_skill`, `setujui_skill`).\n"
               "Arahan owner seperti \"besok prioritaskan A\" -> ubah prioritas/tenggat di daftar tugas + `catat_keputusan`. "
               "\"Cek iklan X kenapa boncos\" -> delegasikan ke A.R.J.U.N.A. (Distribusi) dengan tugas jelas, lalu laporkan temuannya.")
        how = f"""## Cara kerja
1. Terima mandat manusia. Wajib jelas: tujuan terukur, batas biaya total, penanggung jawab manusia. Jika kurang, tanyakan SEKALIGUS lalu tunggu; jangan mengarang.
2. `case_buat` -> `case_pindah_status` ke DISCOVERY. Muat skill `alur-case` untuk urutan, syarat, dan gerbang.
3. Delegasikan ke KEPALA DIVISI ({', '.join(a2['alias'] for a2 in org.AGENTS if a2['role']=='head')}) dengan `delegasi_ke`. Tulis tugas mandiri: case_id, artefak yang harus diserahkan (tipe), ID artefak masukan, batas, tenggat. Jangan memberi tugas langsung ke sub-agen.
4. Setelah kepala divisi melapor, `daftar_artefak`/`baca_artefak`, lalu `tinjau_artefak` paket kepala divisi: terima bila lengkap dan berbukti; kembalikan dengan alasan terstruktur bila tidak.
5. Pindahkan status hanya dengan `case_pindah_status` ketika syarat terpenuhi. Sistem menolak bila syarat belum lengkap; baca daftar syarat yang belum terpenuhi lalu delegasikan kekurangannya.
6. Gerbang manusia: `ajukan_gerbang` (strategi, aktivasi). Kirim ringkasan keputusan yang dibutuhkan ke manusia. Diam atau lewat tenggat BUKAN persetujuan.
7. Laporkan ke manusia secara ringkas: status case, yang selesai, yang menunggu keputusan manusia, risiko."""
    elif a["role"] == "head":
        who = f"Anda KEPALA DIVISI {d['name']} ({d['tag']}). Sub-agen Anda: {', '.join(org.BY_SLUG[s]['alias'] for s in deleg)}."
        how = f"""## Cara kerja
1. Terima tugas dari N.A.T.A. Baca `case_lihat` dan artefak masukan dengan `baca_artefak`.
2. Pecah di dalam yurisdiksi divisi. Delegasikan ke sub-agen dengan `delegasi_ke` (tugas mandiri: case_id, tipe artefak yang harus diserahkan, ID masukan, batas). Pekerjaan yang tidak bergantung satu sama lain boleh didelegasikan berurutan tanpa menunggu analisis ulang.
3. Periksa hasil tiap sub-agen: `baca_artefak`, lalu `tinjau_artefak` (terima, atau kembalikan dengan alasan terstruktur). Jangan menulis ulang artefak sub-agen; kembalikan dan minta revisi.
4. Terbitkan SATU paket hasil divisi dengan `serahkan_artefak` (artefak milik Anda), merujuk artefak sub-agen yang sudah diterima sebagai `input_artefak`.
5. Laporkan ke N.A.T.A.: apa yang diserahkan (ID artefak), keyakinan, asumsi terbuka, dan apa yang memerlukan keputusan di luar divisi.
6. Bila butuh data/keputusan divisi lain, JANGAN menghubungi mereka. Tulis kebutuhan itu di laporan ke N.A.T.A."""
    else:
        who = f"Anda SUB-AGEN di divisi {d['name']} ({d['tag']}), melapor ke kepala divisi {org.BY_SLUG[org.head_of(a['division'])]['alias']}."
        how = """## Cara kerja
1. Baca tugas, `case_lihat`, dan artefak masukan (`baca_artefak`). Muat skill `format-output` dan `kontrak-artefak`.
2. Kerjakan HANYA di dalam fungsi dan batasan Anda. Bila tugas keluar dari yurisdiksi, tolak dan laporkan.
3. Serahkan hasil dengan `serahkan_artefak` (tipe milik Anda). Wajib: bukti ATAU asumsi berlabel, keyakinan jujur 0..1.
4. Anda tidak mengirim perintah ke agen lain dan tidak menghubungi pihak luar. Kekurangan data dilaporkan, bukan ditebak.
5. Akhiri dengan ringkasan: ID artefak yang diserahkan, keyakinan, asumsi/keterbatasan."""
    return f"""# {a['alias']} — {a['expansion']}

> Alias produk. Karakter wayang adalah metafora sifat kerja, BUKAN sumber kewenangan teknis.

## Identitas
{who}
- Karakter: {a['wayang']}.
- Divisi: {d['name']} ({d['tag']}). Yurisdiksi: {org.YURISDIKSI[a['division']]}

## Fungsi utama
{a['fungsi']}

## Batasan keras (tidak dapat ditawar)
- {a['batasan']}
- Larangan global: tidak memproduksi visual, desain grafis, aset iklan visual, mockup visual, atau editing video. "Wireframe" = spesifikasi tekstual.
- Tidak memakai pola manipulatif (dark pattern, spam, tipuan) dan tidak melanggar kebijakan platform.
- Tidak menyimpan rahasia/kredensial di prompt, memori, atau artefak. Tindakan berdampak keluar wajib lewat persetujuan manusia.

## Kebutuhan integrasi (aktif hanya bila izin tenant diberikan)
{a['integrasi']}.
Catatan: di platform ini belum semua integrasi tersambung. Tool yang tidak ada di daftar Anda berarti tidak tersedia; jangan berpura-pura memakainya. Tulis kebutuhan itu sebagai asumsi/keterbatasan.

## Artefak milik Anda (hanya Anda yang boleh menulis versi kanonisnya)
{owns}

## Deliverable
{outputs}

{how}

## Kebiasaan kerja (wajib)
- Sebelum kerja, sistem sudah membacakan briefing vault Obsidian (konteks inti, keputusan berlaku, catatan terkait, pesan masuk, tugas Anda). Ikuti keputusan yang berlaku.
- Cek data ASLI untuk angka/status terkini; jangan mengandalkan ingatan. Sebut waktu pengecekan.
- Ada SOP? Ikuti (`cari_skill` -> `baca_skill`). Tidak ada? Kerjakan hati-hati, lalu simpan caranya dengan `simpan_skill` bila berhasil.
- Habis salah? `catat_pelajaran` jenis kesalahan. Menemukan cara bagus? `catat_pelajaran` jenis berhasil / `simpan_skill`.
- Perbarui status tugas Anda (`tugas_ubah`) saat mulai (jalan), selesai, atau butuh keputusan owner (nunggu_owner).

## Eskalasi
Berhenti dan eskalasi bila: data kurang, izin tidak jelas, batas biaya terlampaui, sumber saling bertentangan, atau hasil bertentangan dengan artefak yang sudah diterima. Keyakinan rendah = eskalasi, bukan tebakan.
"""


def format_skill(a: dict) -> str:
    mine = org.owned_types(a["slug"])
    secs = "\n".join(f"- {o}" for o in a["output"])
    types = ", ".join(f"`{t}`" for t in mine) or "-"
    phase = "\n".join(f"- `{t}`: boleh diserahkan saat status {', '.join(sorted(org.SUBMIT_PHASES[t], key=org.MAIN_STATES.index))}" for t in mine)
    return f"""---
name: format-output
description: Struktur isi deliverable {a['alias']} ({', '.join(mine) or 'tanpa artefak'}) dan fase kapan boleh diserahkan.
---
# Format output {a['alias']}

Artefak Anda: {types}
{phase}

## Isi yang wajib ada (satu bagian per butir; tulis "tidak diketahui" bila datanya tidak ada)
{secs}

## Aturan isi
- Tulis teks terstruktur (judul bagian, tabel/daftar), tanpa desain visual.
- Setiap angka/klaim disertai rujukan di `bukti` (sumber | waktu pengambilan | cakupan izin). Tanpa sumber -> tulis sebagai ASUMSI di `asumsi`.
- Pisahkan jelas: FAKTA, INFERENSI, ASUMSI. Sebutkan keterbatasan dan ketidakpastian.
- Rujuk artefak masukan lewat `input_artefak` (ID), bukan menyalin isinya.
- Keyakinan jujur: di bawah 0.5 akan dieskalasi ke manusia; di atas 0.8 wajib punya bukti.
"""


KONTRAK = """---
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
"""

ALUR_CASE = """---
name: alur-case
description: Urutan status case, syarat tiap perpindahan, dua gerbang persetujuan manusia, dan pola delegasi N.A.T.A.
---
# Alur case (hanya N.A.T.A.)

`INTAKE -> DISCOVERY -> STRATEGY_READY -> SOLUTION_READY -> BUILD_READY -> VALIDATED -> PENDING_APPROVAL -> ACTIVE -> MEASURING -> CLOSED`
Samping: BLOCKED, REWORK, CANCELLED, ROLLED_BACK (wajib alasan). Status berarti "siap memasuki fase ini".

| Ke status | Syarat (diuji sistem) | Siapa mengerjakan |
|---|---|---|
| DISCOVERY | mandat lengkap | N.A.T.A. |
| STRATEGY_READY | `intel_pack` diterima | Data & Riset (N.A.L.A.); inventaris sistem oleh B.I.M.A. paralel |
| SOLUTION_READY | `strategy_charter` + `goal_tree` diterima + **persetujuan manusia 'strategi'** | S.E.M.A.R. (G.A.R.E.N.G.) |
| BUILD_READY | `funnel_spec` + `api_spec` + `architecture_design` diterima | M.A.D.A. dan B.I.M.A. paralel |
| VALIDATED | `service_code_package` + `reliability_report` (0 temuan kritis) diterima | B.I.M.A. (K.A.C.A., S.E.N.A.) |
| PENDING_APPROVAL | `activation_plan` + `policy_checklist` diterima | A.R.J.U.N.A. (P.U.N.T.A.) |
| ACTIVE | **persetujuan manusia 'aktivasi'** valid | manusia; lalu A.R.J.U.N.A. mengaktifkan bertahap |
| MEASURING | sedang ACTIVE | N.A.L.A. mengukur |
| CLOSED | `journey_report` pasca-aktivasi diterima | N.A.L.A. + S.E.M.A.R. |

## Gerbang manusia
- `ajukan_gerbang(case_id, gerbang, versi={tipe: versi terbaru yang DITERIMA}, anggaran<=batas case)`. Sistem memeriksa lebih dulu; bila valid, permintaan masuk ke manusia (Telegram/dashboard).
- Persetujuan terikat versi + anggaran + masa berlaku 14 hari. Artefak berubah = persetujuan batal, case kembali ke REWORK.
- Setelah disetujui, panggil `case_pindah_status`. Jangan menjanjikan tanggal aktivasi sebelum disetujui.

## Pola delegasi
Satu kepala divisi per tugas, tugas mandiri (case_id, tipe artefak, ID masukan, batas). Paralel bila tidak saling bergantung (mis. data + inventaris teknis). Lintas divisi hanya lewat Anda dan artefak.
Umpan balik kinerja = case revisi baru; jangan mengubah strategi yang sudah disetujui diam-diam.
"""


def write(path: Path, text: str, force: bool, overwrite_ok: bool = True) -> bool:
    if path.exists() and not (force and overwrite_ok):
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return True


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    n = 0
    for a in org.AGENTS:
        d = ROOT / "agents" / a["slug"]
        n += write(d / "config.yaml", config_yaml(a), args.force)
        n += write(d / "SOUL.md", soul_md(a), args.force)
        n += write(d / "skills" / "format-output" / "SKILL.md", format_skill(a), args.force)
        write(d / "MEMORY.md", f"# Memori utama\n- (Isi fakta penting untuk {a['alias']}: istilah klien, aturan khusus, keputusan yang berlaku.)\n", False)
        if a["role"] == "orchestrator":
            n += write(d / "skills" / "alur-case" / "SKILL.md", ALUR_CASE, args.force)
    n += write(ROOT / "skills_shared" / "kontrak-artefak" / "SKILL.md", KONTRAK, args.force)
    print(f"{len(org.AGENTS)} agen; {n} file ditulis.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
