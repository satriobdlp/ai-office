"""Alat untuk vault Obsidian, pustaka skill, daftar tugas, pesan antaragen, dan pengawasan tim."""
from __future__ import annotations

import json
import re
import shutil
from datetime import datetime

from . import org
from .tasks import STATUSES, TaskError, Tasks
from .tools import S, Tool, ToolError, clip, obj
from .vault import CRED, FOLDERS, WRITABLE_BY_AGENT, slugify, split_front, with_front

B = lambda desc: {"type": "boolean", "description": desc}  # noqa: E731
N = lambda desc: {"type": "number", "description": desc}   # noqa: E731


def _alias(slug: str) -> str:
    return org.BY_SLUG.get(slug, {}).get("alias", slug)


def _need(ctx, attr: str):
    v = getattr(ctx.rt, attr, None) if ctx.rt else None
    if v is None:
        raise ToolError(f"Fitur {attr} tidak aktif.")
    return v


def _manager_only(ctx, what: str) -> None:
    if ctx.role != "orchestrator":
        raise ToolError(f"Hanya Manajer (N.A.T.A.) yang boleh {what}.")


# ---------------------------------------------------------------- vault
def t_vault_cari(ctx, a):
    v = _need(ctx, "vault")
    folder = (a.get("folder") or "").lower()
    prefix = FOLDERS.get(folder, "") + "/" if folder in FOLDERS else ""
    hits = v.search(a.get("kueri", ""), k=10, prefix=prefix, exclude_prefix=("SOP/_draf/",))
    if not hits:
        return "Tidak ada catatan yang cocok. Jangan mengarang; tanyakan atau cek sumber asli."
    return "\n".join(f"- {h['path']} — {' '.join(str(h['snip']).split())[:240]}" for h in hits)


def t_vault_baca(ctx, a):
    v = _need(ctx, "vault")
    try:
        return v.read(a.get("path", ""))
    except FileNotFoundError:
        raise ToolError("Catatan tidak ditemukan. Gunakan vault_cari untuk menemukan path yang benar.")
    except ValueError as e:
        raise ToolError(str(e))


def t_vault_catat(ctx, a):
    v = _need(ctx, "vault")
    folder = (a.get("folder") or "").lower()
    if folder not in WRITABLE_BY_AGENT:
        raise ToolError(f"Folder yang boleh ditulis: {', '.join(sorted(WRITABLE_BY_AGENT))}. Keputusan lewat catat_keputusan, SOP lewat simpan_skill.")
    tags = [t for t in re.split(r"[,\s]+", a.get("tags") or "") if t]
    try:
        rel = v.write_note(folder, a.get("judul", ""), a.get("isi", ""), {"tags": tags} if tags else None,
                           author=_alias(ctx.agent), mode=a.get("mode") or "baru")
    except ValueError as e:
        raise ToolError(str(e))
    return f"Tersimpan di vault: {rel}"


def t_catat_keputusan(ctx, a):
    v = _need(ctx, "vault")
    oleh = (a.get("diputuskan_oleh") or "").strip()
    if not oleh:
        raise ToolError("Isi diputuskan_oleh (mis. 'Owner via Telegram 1 Okt'). Jangan mencatat keputusan yang belum diambil manusia/berwenang.")
    try:
        rel = v.decision(a.get("judul", ""), a.get("keputusan", ""), a.get("alasan", ""), oleh, _alias(ctx.agent),
                         a.get("case_id", ""), a.get("berlaku_sampai", ""))
    except ValueError as e:
        raise ToolError(str(e))
    v.log(_alias(ctx.agent), f"mencatat keputusan [[{rel[:-3]}]]")
    return f"Keputusan dicatat: {rel}"


# ---------------------------------------------------------------- skill & pelajaran
def t_cari_skill(ctx, a):
    ctx.skills.reload()
    hits = ctx.skills.search(a.get("kueri", ""), k=10)
    if not hits:
        return "Tidak ada SOP yang cocok. Kerjakan hati-hati, lalu simpan cara kerjanya dengan simpan_skill bila berhasil."
    return "\n".join(f"- {s.name}{' [DRAF]' if s.source == 'draft' else ''}: {s.description}" for s in hits)


def t_baca_skill(ctx, a):
    ctx.skills.reload()
    body = ctx.skills.read(a.get("nama", ""), a.get("file", "") or "")
    if body is None:
        raise ToolError("Skill/file tidak ada. Cari dulu dengan cari_skill.")
    return body


def _slug(name: str) -> str:
    s = re.sub(r"[^a-z0-9-]+", "-", (name or "").lower()).strip("-")
    if not (3 <= len(s) <= 60):
        raise ToolError("Nama skill 3-60 karakter (huruf kecil, angka, tanda hubung), mis. audit-iklan-meta.")
    return s


def t_simpan_skill(ctx, a):
    v = _need(ctx, "vault")
    name = _slug(a.get("nama", ""))
    desc, body = (a.get("deskripsi") or "").strip(), (a.get("isi") or "").strip()
    if len(desc) < 15 or len(body) < 80:
        raise ToolError("Deskripsi (>=15 karakter: kapan dipakai) dan isi SOP (>=80 karakter: langkah bernomor) wajib.")
    if CRED.search(body):
        raise ToolError("SOP tidak boleh berisi kredensial.")
    existing = ctx.skills.items.get(name)
    meta = {"name": name, "description": desc[:300], "status": "draf", "owner": ctx.agent,
            "divisi": [ctx.division] if ctx.division and ctx.division != "komando" else [],
            "dibuat": datetime.now().strftime("%Y-%m-%d %H:%M"), "alasan": (a.get("alasan") or "")[:300]}
    if existing and existing.source != "draft":
        meta["revisi_dari"] = existing.name
    p = v.root / "SOP" / "_draf" / ctx.agent / f"{name}.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(with_front(meta, f"# {name}\n\n{body}"), encoding="utf-8")
    ctx.skills.library.reload(force=True)
    ctx.skills.reload()
    v.log(_alias(ctx.agent), f"mengusulkan skill draf `{name}`" + (" (revisi)" if existing else ""))
    return (f"Draf skill '{name}' tersimpan ({v.rel(p)}). Langsung bisa Anda pakai; berlaku untuk tim setelah disetujui Manajer/owner.")


def t_catat_pelajaran(ctx, a):
    v = _need(ctx, "vault")
    jenis = (a.get("jenis") or "berhasil").lower()
    if jenis not in ("berhasil", "kesalahan"):
        raise ToolError("jenis: berhasil | kesalahan")
    body = (a.get("isi") or "").strip()
    if len(body) < 30:
        raise ToolError("Tulis pelajaran yang bisa dipakai ulang: konteks, apa yang terjadi, cara yang benar (>=30 karakter).")
    callout = "> [!success] Cara yang terbukti berhasil" if jenis == "berhasil" else "> [!warning] Kesalahan — jangan diulang"
    skill = (a.get("skill_terkait") or "").strip()
    rel = v.write_note("pelajaran", f"{datetime.now():%Y-%m-%d} {_alias(ctx.agent)} {a.get('judul', '')}",
                       f"{callout}\n\n{body}" + (f"\n\nSkill terkait: `{skill}`" if skill else ""),
                       {"jenis": jenis, "tags": ["pelajaran", jenis], "agen": _alias(ctx.agent)}, author=_alias(ctx.agent))
    v.log(_alias(ctx.agent), f"mencatat pelajaran ({jenis}) [[{rel[:-3]}]]")
    return f"Pelajaran tersimpan: {rel}. Bila ini mengubah cara kerja, perbarui SOP-nya dengan simpan_skill."


def approve_skill(vault, name: str, author: str, approve: bool, by: str, note: str = "") -> str:
    """Promosikan draf menjadi SOP aktif (atau tolak). Dipakai alat Manajer dan dashboard."""
    src = vault.root / "SOP" / "_draf" / author / f"{name}.md"
    if not src.is_file():
        raise ToolError(f"Draf '{name}' milik {author} tidak ada.")
    meta, body = split_front(src.read_text(encoding="utf-8"))
    if not approve:
        arch = vault.root / "SOP" / "_arsip" / f"DITOLAK {name} {datetime.now():%Y%m%d-%H%M%S}.md"
        arch.parent.mkdir(parents=True, exist_ok=True)
        meta.update({"status": "ditolak", "ditolak_oleh": by, "catatan": note[:300]})
        arch.write_text(with_front(meta, body), encoding="utf-8")
        src.unlink()
        vault.log(by, f"menolak draf skill `{name}` dari {_alias(author)}")
        return f"Draf '{name}' ditolak dan diarsipkan."
    div = (meta.get("divisi") or [""])
    div = div[0] if isinstance(div, list) and div else (div if isinstance(div, str) else "")
    folder = org.DIVISIONS.get(div, {}).get("name", "Umum") if div else "Umum"
    dst = vault.root / "SOP" / slugify(folder) / f"{name}.md"
    dst.parent.mkdir(parents=True, exist_ok=True)
    for old in (vault.root / "SOP").rglob(f"{name}.md"):
        if "_draf" in old.parts or "_arsip" in old.parts or old == src:
            continue
        arch = vault.root / "SOP" / "_arsip" / f"{name} {datetime.now():%Y%m%d-%H%M%S}.md"
        arch.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(old), str(arch))
    meta.update({"status": "aktif", "disetujui_oleh": by, "disetujui": datetime.now().strftime("%Y-%m-%d %H:%M")})
    dst.write_text(with_front(meta, body), encoding="utf-8")
    src.unlink()
    vault.log(by, f"menyetujui skill `{name}` dari {_alias(author)} -> {vault.rel(dst)}")
    return f"Skill '{name}' aktif untuk tim: {vault.rel(dst)}"


def t_setujui_skill(ctx, a):
    _manager_only(ctx, "menyetujui skill")
    v = _need(ctx, "vault")
    res = approve_skill(v, _slug(a.get("nama", "")), (a.get("pembuat") or "").strip(),
                        (a.get("keputusan") or "setujui") == "setujui", _alias(ctx.agent), a.get("catatan", ""))
    ctx.skills.library.reload(force=True)
    ctx.skills.reload()
    return res


def t_daftar_draf_skill(ctx, a):
    _manager_only(ctx, "melihat semua draf skill")
    v = _need(ctx, "vault")
    rows = []
    for p in sorted((v.root / "SOP" / "_draf").glob("*/*.md")):
        meta, _ = split_front(p.read_text(encoding="utf-8", errors="replace"))
        rows.append(f"- {p.stem} oleh {p.parent.name}: {meta.get('description', '')} " + (f"(revisi {meta['revisi_dari']})" if meta.get("revisi_dari") else ""))
    return "\n".join(rows) or "Tidak ada draf skill."


# ---------------------------------------------------------------- tugas
def t_tugas_tambah(ctx, a):
    tk: Tasks = _need(ctx, "tasks")
    try:
        t = tk.add(a.get("judul", ""), ctx.agent, owner=a.get("pemilik") or "", due=a.get("tenggat") or "",
                   priority=int(a.get("prioritas") or 2), status=a.get("status") or "backlog",
                   client=a.get("klien") or "", note=a.get("catatan") or "")
    except (TaskError, ValueError) as e:
        raise ToolError(str(e))
    return "Ditambahkan: " + Tasks.fmt(t)


def t_tugas_ubah(ctx, a):
    tk: Tasks = _need(ctx, "tasks")
    try:
        t = tk.update(int(a.get("id") or 0), ctx.agent, status=a.get("status"), note=a.get("catatan"),
                      priority=a.get("prioritas"), owner=a.get("pemilik"), due=a.get("tenggat"), title=a.get("judul"))
    except (TaskError, ValueError) as e:
        raise ToolError(str(e))
    return "Diperbarui: " + Tasks.fmt(t)


def t_tugas_daftar(ctx, a):
    tk: Tasks = _need(ctx, "tasks")
    rows = tk.list(owner=a.get("pemilik") or "", status=a.get("status") or "", include_done=bool(a.get("termasuk_selesai")))
    return "\n".join(Tasks.fmt(t) for t in rows) or "Tidak ada tugas."


# ---------------------------------------------------------------- pesan & pengawasan
def t_kirim_pesan(ctx, a):
    rt = ctx.rt
    if not rt:
        raise ToolError("Pesan antaragen tidak aktif.")
    try:
        mid = rt.send_message(ctx.agent, (a.get("ke") or "").strip(), a.get("isi") or "",
                              work_now=bool(a.get("kerjakan_sekarang")), notify_owner=bool(a.get("lapor_ke_owner")))
    except TaskError as e:
        raise ToolError(str(e))
    tail = " Penerima mulai mengerjakan di latar belakang; hasilnya masuk ke kotak pesan Anda" + \
           (" dan dilaporkan ke owner." if a.get("lapor_ke_owner") else ".") if a.get("kerjakan_sekarang") else \
           " Akan dibaca penerima saat tugas berikutnya."
    return f"Pesan #{mid} terkirim ke {_alias(a.get('ke', ''))}.{tail}"


def t_cek_tim(ctx, a):
    _manager_only(ctx, "memeriksa seluruh tim")
    return clip(ctx.rt.team_health_text())


def register() -> list[Tool]:
    folder_enum = {"type": "string", "enum": sorted(FOLDERS)}
    return [
        Tool("vault_cari", "Cari catatan di vault Obsidian tim (keputusan, konteks klien, pelajaran, notulen rapat). Pakai sebelum mengandalkan ingatan.",
             obj({"kueri": S("Kata kunci"), "folder": {**folder_enum, "description": "Opsional: batasi ke satu folder"}}, ["kueri"]), t_vault_cari),
        Tool("vault_baca", "Baca satu catatan vault lengkap (path dari vault_cari/briefing).", obj({"path": S("Path relatif, mis. Klien/ABC.md")}, ["path"]), t_vault_baca),
        Tool("vault_catat", "Tulis catatan ke vault (Obsidian Markdown: [[wikilink]], callout). Untuk konteks klien, pelajaran, atau inbox.",
             obj({"folder": {"type": "string", "enum": sorted(WRITABLE_BY_AGENT)}, "judul": S("Judul catatan"), "isi": S("Isi markdown"),
                  "mode": {"type": "string", "enum": ["baru", "tambah"]}, "tags": S("Tag dipisah koma")}, ["folder", "judul", "isi"]), t_vault_catat),
        Tool("catat_keputusan", "Catat keputusan yang SUDAH diambil (oleh owner/pihak berwenang) ke vault/Keputusan agar seluruh tim mengikutinya.",
             obj({"judul": S("Judul singkat"), "keputusan": S("Isi keputusan"), "alasan": S("Alasan/konteks"),
                  "diputuskan_oleh": S("Siapa yang memutuskan dan lewat apa"), "case_id": S("Opsional"), "berlaku_sampai": S("Opsional YYYY-MM-DD")},
                 ["judul", "keputusan", "alasan", "diputuskan_oleh"]), t_catat_keputusan),
        Tool("cari_skill", "Cari SOP/skill di pustaka tim (bisa ratusan). Lakukan sebelum mengerjakan pekerjaan yang belum jelas caranya.",
             obj({"kueri": S("Kata kunci pekerjaan, mis. 'audit iklan meta'")}, ["kueri"]), t_cari_skill),
        Tool("baca_skill", "Muat instruksi lengkap sebuah skill/SOP (opsional: file referensinya).",
             obj({"nama": S("Nama skill"), "file": S("Opsional: file referensi, mis. references/CALLOUTS.md")}, ["nama"]), t_baca_skill),
        Tool("simpan_skill", "Simpan cara kerja yang terbukti berhasil sebagai SOP (masuk sebagai DRAF; aktif untuk tim setelah disetujui Manajer/owner).",
             obj({"nama": S("slug, mis. cek-tracking-form"), "deskripsi": S("Kapan SOP ini dipakai"), "isi": S("Langkah bernomor, cek, jebakan umum"),
                  "alasan": S("Bukti bahwa cara ini berhasil / kesalahan yang dicegah")}, ["nama", "deskripsi", "isi"]), t_simpan_skill),
        Tool("catat_pelajaran", "Catat pelajaran: cara kerja yang bagus atau kesalahan yang baru terjadi, agar tidak diulang.",
             obj({"judul": S("Judul"), "isi": S("Konteks, kejadian, cara yang benar"), "jenis": {"type": "string", "enum": ["berhasil", "kesalahan"]},
                  "skill_terkait": S("Opsional")}, ["judul", "isi", "jenis"]), t_catat_pelajaran),
        Tool("daftar_draf_skill", "Manajer: lihat draf skill usulan agen.", obj({}), t_daftar_draf_skill),
        Tool("setujui_skill", "Manajer: setujui/tolak draf skill agar berlaku untuk tim.",
             obj({"nama": S("Nama skill"), "pembuat": S("slug agen pembuat"), "keputusan": {"type": "string", "enum": ["setujui", "tolak"]},
                  "catatan": S("Alasan")}, ["nama", "pembuat", "keputusan"]), t_setujui_skill),
        Tool("tugas_tambah", "Tambah tugas ke daftar tugas tim. Agen biasa hanya untuk dirinya; Manajer untuk siapa pun.",
             obj({"judul": S("Judul tugas"), "pemilik": S("slug agen, atau 'owner' untuk tugas manusia"), "tenggat": S("YYYY-MM-DD"),
                  "prioritas": N("1 tinggi, 2 normal, 3 rendah"), "status": {"type": "string", "enum": STATUSES}, "klien": S("Opsional"),
                  "catatan": S("Opsional")}, ["judul"]), t_tugas_tambah),
        Tool("tugas_ubah", "Ubah tugas: status/catatan (pemilik tugas), atau prioritas/pemilik/tenggat (hanya Manajer).",
             obj({"id": N("Nomor tugas"), "status": {"type": "string", "enum": STATUSES}, "catatan": S("Tambahan catatan"),
                  "prioritas": N("1-3"), "pemilik": S("slug agen"), "tenggat": S("YYYY-MM-DD"), "judul": S("Judul baru")}, ["id"]), t_tugas_ubah),
        Tool("tugas_daftar", "Lihat daftar tugas (default: yang belum selesai).",
             obj({"pemilik": S("Opsional slug agen"), "status": {"type": "string", "enum": STATUSES}, "termasuk_selesai": B("Sertakan yang selesai")}), t_tugas_daftar),
        Tool("kirim_pesan", "Kirim pesan ke agen lain (atasan/bawahan langsung; Manajer ke siapa pun). Tidak menunggu jawaban, kecuali kerjakan_sekarang.",
             obj({"ke": S("slug agen tujuan"), "isi": S("Pesan lengkap dan mandiri"), "kerjakan_sekarang": B("Penerima langsung mengerjakan di latar belakang"),
                  "lapor_ke_owner": B("Hasil dikirim juga ke owner (Telegram)")}, ["ke", "isi"]), t_kirim_pesan),
        Tool("cek_tim", "Manajer: status semua agen (bekerja/siaga/macet/error), persetujuan tertunda, insiden.", obj({}), t_cek_tim),
    ]
