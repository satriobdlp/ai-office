"""Pustaka skill/SOP. Bisa ratusan file: diindeks (FTS) dan dicari, tidak dimuat semua ke prompt.

Sumber (urutan prioritas naik; nama sama -> yang belakangan menang):
  1. skills_shared/<nama>/SKILL.md         (bawaan platform, termasuk skill Obsidian dari kepano)
  2. <vault>/SOP/**/*.md                   (SOP aktif milik tim; bisa diedit di Obsidian)
  3. agents/<agen>/skills/<nama>/SKILL.md  (khusus satu agen)
  4. <vault>/SOP/_draf/<agen>/*.md         (draf buatan agen; HANYA terlihat oleh pembuatnya sampai disetujui)

Properti frontmatter yang dikenali: name, description, status (aktif|draf), owner, divisi (string/list), tags.
"""
from __future__ import annotations

import re
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

from .vault import split_front

CATALOG_FULL_MAX = 30     # di bawah ini katalog lengkap masuk prompt; di atasnya hanya yang relevan + cari_skill
CATALOG_TOP = 12


@dataclass
class Skill:
    name: str
    description: str
    path: Path
    source: str = "shared"            # shared | sop | agent | draft
    status: str = "aktif"
    owner: str = ""
    divisi: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)


def _as_list(v) -> list[str]:
    if not v:
        return []
    if isinstance(v, str):
        return [x.strip() for x in v.split(",") if x.strip()]
    return [str(x) for x in v]


def parse_skill(p: Path, source: str, owner: str = "") -> Skill | None:
    try:
        meta, body = split_front(p.read_text(encoding="utf-8", errors="replace"))
    except OSError:
        return None
    name = str(meta.get("name") or (p.parent.name if p.name == "SKILL.md" else p.stem)).strip()
    desc = str(meta.get("description") or "").strip()
    if not desc:  # SOP tanpa deskripsi: ambil kalimat pertama
        first = next((ln for ln in body.splitlines() if ln.strip() and not ln.startswith("#")), "")
        desc = first.strip()[:160]
    status = str(meta.get("status") or ("draf" if source == "draft" else "aktif")).lower()
    return Skill(name, desc, p, source, status, str(meta.get("owner") or owner), _as_list(meta.get("divisi")), _as_list(meta.get("tags")))


class SkillLibrary:
    """Satu pustaka untuk semua agen (dipegang Runtime). Indeks FTS diperbarui bila ada file berubah."""

    def __init__(self, shared_dir: Path, sop_dir: Path | None, db=None):
        self.shared_dir, self.sop_dir, self.db = shared_dir, sop_dir, db
        self.items: list[Skill] = []
        self._sig = None
        self._lock = threading.RLock()
        self._checked = 0.0
        self.fts = False
        if db is not None:
            with db.lock:
                try:
                    db.conn.execute("CREATE VIRTUAL TABLE IF NOT EXISTS skills_fts USING fts5(path UNINDEXED, name, description, body)")
                    self.fts = True
                except Exception:  # noqa: BLE001
                    self.fts = False
                db.conn.commit()
        self.reload(force=True)

    def _files(self) -> list[tuple[Path, str, str]]:
        out = []
        if self.shared_dir and self.shared_dir.exists():
            out += [(p, "shared", "") for p in sorted(self.shared_dir.glob("*/SKILL.md"))]
        if self.sop_dir and self.sop_dir.exists():
            for p in sorted(self.sop_dir.rglob("*.md")):
                rel = p.relative_to(self.sop_dir).parts
                if rel[0] == "_arsip" or any(x.startswith(".") for x in rel):
                    continue
                if rel[0] == "_draf":
                    if len(rel) >= 3:
                        out.append((p, "draft", rel[1]))
                    continue
                if p.parent != self.sop_dir and (p.parent / "SKILL.md").exists() and p.name != "SKILL.md":
                    continue   # file referensi di dalam folder skill
                out.append((p, "sop", ""))
        return out

    def reload(self, force: bool = False) -> None:
        with self._lock:
            if not force and time.time() - self._checked < 3:
                return
            self._checked = time.time()
            files = self._files()
            sig = tuple((str(p), p.stat().st_mtime) for p, _, _ in files)
            if sig == self._sig and not force:
                return
            self._sig = sig
            self.items = [s for s in (parse_skill(p, src, own) for p, src, own in files) if s]
            if self.fts and self.db is not None:
                with self.db.lock:
                    c = self.db.conn
                    c.execute("DELETE FROM skills_fts")
                    for s in self.items:
                        _, body = split_front(s.path.read_text(encoding="utf-8", errors="replace"))
                        c.execute("INSERT INTO skills_fts(path, name, description, body) VALUES (?,?,?,?)",
                                  (str(s.path), s.name, s.description, body[:20000]))
                    c.commit()

    def search_paths(self, query: str, k: int = 20) -> list[str]:
        words = [w for w in re.findall(r"\w+", (query or "").lower()) if len(w) >= 3][:12]
        if not words:
            return []
        if self.fts and self.db is not None:
            q = " OR ".join(f'"{w}"' for w in words)
            rows = self.db.q("SELECT path FROM skills_fts WHERE skills_fts MATCH ? ORDER BY bm25(skills_fts, 0, 10.0, 5.0, 1.0) LIMIT ?", (q, k))
            return [r["path"] for r in rows]
        scored = []
        for s in self.items:
            hay = f"{s.name} {s.description}".lower()
            n = sum(w in hay for w in words)
            if n:
                scored.append((n, str(s.path)))
        return [p for _, p in sorted(scored, reverse=True)[:k]]


class Skills:
    """Tampilan pustaka untuk SATU agen (filter divisi, draf milik sendiri, skill khusus agen)."""
    MAX_CHARS = 12000

    def __init__(self, dirs: list[Path] | None = None, library: SkillLibrary | None = None, agent: str = "",
                 division: str = "", role: str = "sub"):
        dirs = dirs or []
        self.agent, self.division, self.role = agent, division, role
        self.library = library or SkillLibrary(dirs[0] if dirs else Path("/nonexistent"), None)
        self.agent_dir = dirs[-1] if len(dirs) > 1 else None
        self.items: dict[str, Skill] = {}
        self.reload()

    def _visible(self, s: Skill) -> bool:
        if s.source == "draft":
            return s.owner == self.agent
        if s.status not in ("aktif", "active"):
            return False
        if s.divisi and self.role != "orchestrator" and self.division not in s.divisi and "semua" not in s.divisi:
            return False
        return True

    def reload(self) -> None:
        self.library.reload()
        items: dict[str, Skill] = {}
        for s in self.library.items:
            if s.source != "draft" and self._visible(s):
                items[s.name] = s
        if self.agent_dir and self.agent_dir.exists():
            for p in sorted(self.agent_dir.glob("*/SKILL.md")):
                s = parse_skill(p, "agent", self.agent)
                if s:
                    items[s.name] = s
        for s in self.library.items:
            if s.source == "draft" and self._visible(s):
                items[s.name] = s
        self.items = items

    def search(self, query: str, k: int = 10) -> list[Skill]:
        by_path = {str(s.path): s for s in self.items.values()}
        out = [by_path[p] for p in self.library.search_paths(query, k * 3) if p in by_path]
        own = [s for s in self.items.values() if s.source == "agent" and s not in out]
        words = [w for w in re.findall(r"\w+", (query or "").lower()) if len(w) >= 3]
        out += [s for s in own if any(w in f"{s.name} {s.description}".lower() for w in words)]
        return out[:k]

    @staticmethod
    def _line(s: Skill) -> str:
        tag = " [DRAF milik Anda]" if s.source == "draft" else ""
        return f"- {s.name}{tag}: {s.description}"

    def catalog(self, task: str = "") -> str:
        if not self.items:
            return "(belum ada skill)"
        if len(self.items) <= CATALOG_FULL_MAX:
            return "\n".join(self._line(s) for s in self.items.values())
        pinned = [s for s in self.items.values() if s.source in ("agent", "draft")]
        rel = [s for s in self.search(task, CATALOG_TOP) if s not in pinned]
        shown = pinned + rel
        return ("\n".join(self._line(s) for s in shown) +
                f"\n(Menampilkan {len(shown)} dari {len(self.items)} skill yang paling relevan. "
                "Cari SOP lain dengan cari_skill sebelum mengerjakan hal baru.)")

    def read(self, name: str, file: str = "") -> str | None:
        s = self.items.get(name)
        if not s:
            return None
        if file:
            base = s.path.parent.resolve()
            p = (base / file).resolve()
            if not p.is_relative_to(base) or not p.is_file() or s.path.name != "SKILL.md":
                return None
            return p.read_text(encoding="utf-8", errors="replace")[: self.MAX_CHARS]
        meta, body = split_front(s.path.read_text(encoding="utf-8", errors="replace"))
        refs = ""
        if s.path.name == "SKILL.md":
            extra = sorted(x.relative_to(s.path.parent).as_posix() for x in s.path.parent.rglob("*.md") if x.name != "SKILL.md")
            if extra:
                refs = "\n\n(File referensi, muat dengan baca_skill nama + file: " + ", ".join(extra) + ")"
        head = "[DRAF — belum disetujui; pakai dengan hati-hati]\n" if s.source == "draft" else ""
        return (head + body)[: self.MAX_CHARS] + refs
