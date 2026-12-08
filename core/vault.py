"""Vault Obsidian: otak bersama tim (keputusan, konteks, SOP, pelajaran, rapat, log).

Folder vault adalah folder Markdown biasa. Buka dengan Obsidian (sinkron lewat Syncthing/Git, lihat docs/OBSIDIAN.md).
Prinsip:
- Agen WAJIB membaca konteks sebelum kerja: `briefing()` disuntikkan otomatis oleh sistem ke setiap tugas
  (bukan bergantung pada kepatuhan model).
- Catatan ditulis dalam Obsidian Flavored Markdown (properti YAML, [[wikilink]], callout).
- Path selalu dibatasi di dalam vault; hanya .md/.base/.canvas.
"""
from __future__ import annotations

import re
import threading
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

FOLDERS = {
    "keputusan": "Keputusan", "konteks": "Konteks", "pelajaran": "Pelajaran", "rapat": "Rapat",
    "log": "Log", "sop": "SOP", "inbox": "Inbox", "klien": "Klien",
}
WRITABLE_BY_AGENT = {"konteks", "pelajaran", "inbox", "klien"}   # keputusan/rapat/log/sop lewat alat khusus
ALLOWED_EXT = {".md", ".base", ".canvas"}
MAX_READ = 12000

INTI = """---
type: konteks
tags: [konteks, inti]
---
# Konteks inti

> [!info] Catatan ini SELALU dibaca semua agen sebelum bekerja. Isi dengan hal yang benar-benar berlaku.

## Perusahaan
- Nama, layanan utama, wilayah:
- Klien aktif (gunakan [[Klien/Nama Klien]] untuk detail):

## Aturan kerja yang berlaku
- Jam kerja & cara menghubungi owner:
- Batas biaya tanpa persetujuan: 0 (semua pengeluaran lewat persetujuan)

## Istilah
-
"""

MULAI = """---
type: panduan
---
# Mulai di sini

Vault ini dipakai bersama oleh tim karyawan AI dan Anda.

| Folder | Isi | Siapa menulis |
|---|---|---|
| `Konteks/` | Konteks inti, profil klien, cara kerja. `Konteks/_Inti.md` selalu dibaca. | Anda, agen |
| `Keputusan/` | Satu catatan per keputusan (tanggal, oleh, alasan, berlaku). | N.A.T.A./agen atas arahan Anda |
| `SOP/` | Skill/SOP yang aktif. `SOP/_draf/` = usulan agen menunggu persetujuan. | Anda; agen lewat draf |
| `Pelajaran/` | Cara kerja yang terbukti bagus dan kesalahan yang jangan diulang. | agen |
| `Rapat/` | Notulen rapat subuh & malam otomatis. | sistem |
| `Log/` | Log harian ringkas (selesai, error, insiden). | sistem |
| `Klien/` | Satu catatan per klien. | Anda, agen |
"""


def slugify(s: str, n: int = 80) -> str:
    s = re.sub(r"[\\/:*?\"<>|#^\[\]\n\r\t]+", " ", s or "").strip()
    s = re.sub(r"\s+", " ", s)
    return s[:n].strip(" .") or "catatan"


def split_front(text: str) -> tuple[dict, str]:
    if text.startswith("---"):
        parts = text.split("\n---", 1)
        if len(parts) == 2:
            try:
                meta = yaml.safe_load(parts[0].lstrip("-")) or {}
                return (meta if isinstance(meta, dict) else {}), parts[1].lstrip("-").lstrip("\n")
            except yaml.YAMLError:
                return {}, text
    return {}, text


def with_front(props: dict, body: str) -> str:
    fm = yaml.safe_dump(props, allow_unicode=True, sort_keys=False, default_flow_style=None).strip()
    return f"---\n{fm}\n---\n{body.strip()}\n"


CRED = re.compile(r"(password|passwd|api[_-]?key|secret|token)\s*[:=]\s*\S{6,}", re.I)


class Vault:
    def __init__(self, root: Path, db, timezone: str = "Asia/Jakarta"):
        self.root = Path(root)
        self.db = db
        self.tz = ZoneInfo(timezone)
        self._lock = threading.RLock()
        self._last_refresh = 0.0
        self.ensure()
        with db.lock:
            db.conn.execute("CREATE TABLE IF NOT EXISTS vault_meta(path TEXT PRIMARY KEY, mtime REAL, title TEXT)")
            try:
                db.conn.execute("CREATE VIRTUAL TABLE IF NOT EXISTS vault_fts USING fts5(path UNINDEXED, title, body)")
                self.fts = True
            except Exception:  # noqa: BLE001
                db.conn.execute("CREATE TABLE IF NOT EXISTS vault_plain(path TEXT PRIMARY KEY, title TEXT, body TEXT)")
                self.fts = False
            db.conn.commit()

    # ---------- dasar ----------
    def now(self) -> datetime:
        return datetime.now(self.tz)

    def ensure(self) -> None:
        for f in FOLDERS.values():
            (self.root / f).mkdir(parents=True, exist_ok=True)
        (self.root / "SOP" / "_draf").mkdir(parents=True, exist_ok=True)
        if not (self.root / "Konteks" / "_Inti.md").exists():
            (self.root / "Konteks" / "_Inti.md").write_text(INTI, encoding="utf-8")
        if not (self.root / "00 Mulai di sini.md").exists():
            (self.root / "00 Mulai di sini.md").write_text(MULAI, encoding="utf-8")

    def safe(self, rel: str) -> Path:
        rel = (rel or "").strip().lstrip("/")
        if not rel.lower().endswith(tuple(ALLOWED_EXT)):
            rel += ".md"
        p = (self.root / rel).resolve()
        if not p.is_relative_to(self.root.resolve()) or any(part.startswith(".") for part in p.relative_to(self.root.resolve()).parts):
            raise ValueError("Path di luar vault tidak diizinkan.")
        return p

    def rel(self, p: Path) -> str:
        return p.resolve().relative_to(self.root.resolve()).as_posix()

    # ---------- indeks ----------
    def refresh(self, force: bool = False) -> None:
        with self._lock:
            if not force and time.time() - self._last_refresh < 3:
                return
            self._last_refresh = time.time()
            seen = set()
            known = {r["path"]: r["mtime"] for r in self.db.q("SELECT path, mtime FROM vault_meta")}
            for p in self.root.rglob("*.md"):
                if any(part.startswith(".") for part in p.relative_to(self.root).parts):
                    continue
                rel = p.relative_to(self.root).as_posix()
                seen.add(rel)
                mt = p.stat().st_mtime
                if known.get(rel) == mt:
                    continue
                text = p.read_text(encoding="utf-8", errors="replace")
                meta, body = split_front(text)
                title = str(meta.get("title") or meta.get("name") or p.stem)
                tags = " ".join(map(str, meta.get("tags") or [])) if isinstance(meta.get("tags"), list) else str(meta.get("tags") or "")
                self._index_put(rel, title, f"{tags}\n{meta.get('description', '')}\n{body}"[:60000], mt)
            for rel in set(known) - seen:
                self._index_del(rel)

    def _index_put(self, rel: str, title: str, body: str, mt: float) -> None:
        with self.db.lock:
            c = self.db.conn
            if self.fts:
                c.execute("DELETE FROM vault_fts WHERE path=?", (rel,))
                c.execute("INSERT INTO vault_fts(path, title, body) VALUES (?,?,?)", (rel, title, body))
            else:
                c.execute("INSERT OR REPLACE INTO vault_plain(path, title, body) VALUES (?,?,?)", (rel, title, body))
            c.execute("INSERT OR REPLACE INTO vault_meta(path, mtime, title) VALUES (?,?,?)", (rel, mt, title))
            c.commit()

    def _index_del(self, rel: str) -> None:
        with self.db.lock:
            c = self.db.conn
            c.execute("DELETE FROM vault_fts WHERE path=?" if self.fts else "DELETE FROM vault_plain WHERE path=?", (rel,))
            c.execute("DELETE FROM vault_meta WHERE path=?", (rel,))
            c.commit()

    @staticmethod
    def fts_query(q: str) -> str:
        words = [w for w in re.findall(r"[\w]+", (q or "").lower()) if len(w) >= 3][:12]
        return " OR ".join(f'"{w}"' for w in words)

    def search(self, query: str, k: int = 8, prefix: str = "", exclude_prefix: tuple = ()) -> list[dict]:
        self.refresh()
        q = self.fts_query(query)
        if not q:
            return []
        if self.fts:
            rows = self.db.q("SELECT path, title, snippet(vault_fts, 2, '[', ']', ' … ', 18) AS snip, bm25(vault_fts) AS s "
                             "FROM vault_fts WHERE vault_fts MATCH ? ORDER BY s LIMIT ?", (q, k * 4))
        else:
            w = q.split(" OR ")[0].strip('"')
            rows = self.db.q("SELECT path, title, substr(body,1,200) AS snip FROM vault_plain WHERE body LIKE ? LIMIT ?", (f"%{w}%", k * 4))
        out = [r for r in rows if r["path"].startswith(prefix) and not r["path"].startswith(exclude_prefix or ("\0",))]
        return out[:k]

    # ---------- baca/tulis ----------
    def read(self, rel: str, limit: int = MAX_READ) -> str:
        p = self.safe(rel)
        if not p.is_file():
            raise FileNotFoundError(rel)
        t = p.read_text(encoding="utf-8", errors="replace")
        return t if len(t) <= limit else t[:limit] + f"\n…[dipotong, total {len(t)} karakter]"

    def write_note(self, folder: str, title: str, body: str, props: dict | None = None, author: str = "",
                   mode: str = "baru") -> str:
        if folder not in FOLDERS:
            raise ValueError(f"Folder tidak dikenal: {folder}")
        if CRED.search(body or ""):
            raise ValueError("Catatan tampak berisi kredensial. Jangan menyimpan rahasia di vault.")
        if len(body or "") > 100_000:
            raise ValueError("Catatan terlalu besar (>100KB).")
        name = slugify(title)
        p = self.safe(f"{FOLDERS[folder]}/{name}.md")
        now = self.now()
        with self._lock:
            if mode == "tambah" and p.exists():
                with p.open("a", encoding="utf-8") as f:
                    f.write(f"\n\n## {now:%Y-%m-%d %H:%M} · {author}\n{body.strip()}\n")
            else:
                if p.exists() and mode == "baru":
                    p = self.safe(f"{FOLDERS[folder]}/{name} {now:%Y%m%d-%H%M%S}.md")
                meta = {"title": title, "type": folder, "dibuat": now.strftime("%Y-%m-%d %H:%M"), "oleh": author}
                meta.update(props or {})
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(with_front(meta, f"# {title}\n\n{body}"), encoding="utf-8")
        self._last_refresh = 0
        return self.rel(p)

    def decision(self, title: str, keputusan: str, alasan: str, diputuskan_oleh: str, dicatat_oleh: str,
                 case_id: str = "", berlaku: str = "", terkait: list[str] | None = None) -> str:
        today = self.now().strftime("%Y-%m-%d")
        links = "\n".join(f"- [[{slugify(t)}]]" for t in (terkait or []))
        body = (f"> [!important] Keputusan\n> {keputusan.strip()}\n\n## Alasan\n{alasan.strip() or '-'}\n\n"
                f"## Diputuskan oleh\n{diputuskan_oleh}\n" + (f"\n## Terkait\n{links}\n" if links else ""))
        props = {"status": "berlaku", "diputuskan_oleh": diputuskan_oleh, "tanggal": today,
                 "tags": ["keputusan"] + ([case_id] if case_id else [])}
        if case_id:
            props["case"] = case_id
        if berlaku:
            props["berlaku_sampai"] = berlaku
        return self.write_note("keputusan", f"{today} {title}", body, props, dicatat_oleh)

    def log(self, who: str, line: str) -> None:
        now = self.now()
        p = self.root / "Log" / f"{now:%Y-%m-%d}.md"
        with self._lock:
            if not p.exists():
                p.write_text(with_front({"type": "log", "tanggal": f"{now:%Y-%m-%d}"}, f"# Log {now:%Y-%m-%d}"), encoding="utf-8")
            with p.open("a", encoding="utf-8") as f:
                f.write(f"- {now:%H:%M} **{who}** {' '.join(str(line).split())[:400]}\n")

    def recent(self, folder: str, n: int = 5) -> list[Path]:
        d = self.root / FOLDERS[folder]
        files = [p for p in d.glob("*.md")] if d.exists() else []
        return sorted(files, key=lambda p: p.stat().st_mtime, reverse=True)[:n]

    # ---------- briefing wajib ----------
    def briefing(self, task: str, extra: str = "", max_chars: int = 3500) -> tuple[str, list[str]]:
        """Konteks yang dibaca SEBELUM kerja. Mengembalikan (teks, daftar path yang dibaca)."""
        used: list[str] = []
        parts: list[str] = []
        inti = self.root / "Konteks" / "_Inti.md"
        if inti.exists():
            _, body = split_front(inti.read_text(encoding="utf-8", errors="replace"))
            parts.append("### Konteks inti (Konteks/_Inti.md)\n" + body.strip()[:1500])
            used.append("Konteks/_Inti.md")
        dec = self.recent("keputusan", 5)
        if dec:
            lines = []
            for p in dec:
                meta, body = split_front(p.read_text(encoding="utf-8", errors="replace"))
                if str(meta.get("status", "berlaku")) != "berlaku":
                    continue
                first = re.sub(r"[>\[\]!#]|important|Keputusan", " ", body.split("## Alasan")[0])
                lines.append(f"- [[{p.stem}]]: {' '.join(first.split())[:180]}")
                used.append(self.rel(p))
            if lines:
                parts.append("### Keputusan terbaru yang berlaku\n" + "\n".join(lines))
        hits = self.search(task, k=4, exclude_prefix=("Log/", "SOP/_draf/", "Konteks/_Inti.md"))
        if hits:
            parts.append("### Catatan terkait tugas ini (baca lengkap dengan vault_baca bila perlu)\n" +
                         "\n".join(f"- `{h['path']}` — {' '.join(str(h['snip']).split())[:220]}" for h in hits))
            used += [h["path"] for h in hits]
        if extra:
            parts.append(extra)
        text = "\n\n".join(parts)
        if len(text) > max_chars:
            text = text[:max_chars] + "\n…[briefing dipotong]"
        return text, used
