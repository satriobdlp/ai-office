"""Memori tiga lapis:
1. Sesi        -> riwayat percakapan (tabel messages)
2. Fakta       -> catatan singkat yang bisa dicari (SQLite FTS5)
3. Memori utama-> MEMORY.md, selalu dimuat ke prompt, bisa dibaca/diedit manusia
"""
from __future__ import annotations

import re
import time
from pathlib import Path

from .db import DB


class Memory:
    LONGTERM_CAP = 6000  # karakter; menjaga prompt tetap ringkas

    def __init__(self, agent: str, agent_dir: Path, db: DB):
        self.agent = agent
        self.db = db
        self.path = agent_dir / "MEMORY.md"
        if not self.path.exists():
            self.path.write_text("# Memori utama\n", encoding="utf-8")

    # --- memori utama (file) ---
    def read_longterm(self) -> str:
        return self.path.read_text(encoding="utf-8")

    def add_longterm(self, line: str) -> str:
        line = " ".join(line.strip().split())
        if not line:
            return "Teks kosong."
        cur = self.read_longterm().rstrip("\n")
        new = f"{cur}\n- {line}\n"
        if len(new) > self.LONGTERM_CAP:
            return ("DITOLAK: memori utama penuh. Ringkas isinya dulu dengan "
                    "memori_utama_ganti (gabungkan butir yang mirip, buang yang usang).")
        self.path.write_text(new, encoding="utf-8")
        return "Tersimpan di memori utama."

    def replace_longterm(self, text: str) -> str:
        if len(text) > self.LONGTERM_CAP:
            return f"DITOLAK: maksimal {self.LONGTERM_CAP} karakter (sekarang {len(text)})."
        self.path.write_text(text.rstrip("\n") + "\n", encoding="utf-8")
        return "Memori utama diperbarui."

    # --- fakta (FTS5) ---
    def remember(self, text: str, tags: str = "") -> int:
        cur = self.db.x("INSERT INTO facts(agent, ts, text, tags) VALUES (?,?,?,?)",
                        (self.agent, time.time(), text.strip(), tags.strip()))
        fid = cur.lastrowid
        if self.db.fts:
            self.db.x("INSERT INTO facts_fts(rowid, text, tags) VALUES (?,?,?)", (fid, text, tags))
        return fid

    @staticmethod
    def _terms(query: str) -> list[str]:
        return [t for t in re.findall(r"\w+", query.lower()) if len(t) > 1][:8]

    def search(self, query: str, limit: int = 5) -> list[dict]:
        terms = self._terms(query)
        if not terms:
            return []
        if self.db.fts:
            match = " OR ".join(f'"{t}"' for t in terms)
            return self.db.q(
                "SELECT f.id, f.ts, f.text, f.tags FROM facts_fts JOIN facts f ON f.id = facts_fts.rowid "
                "WHERE facts_fts MATCH ? AND f.agent = ? ORDER BY rank LIMIT ?",
                (match, self.agent, limit))
        clause = " OR ".join("lower(text) LIKE ?" for _ in terms)
        return self.db.q(
            f"SELECT id, ts, text, tags FROM facts WHERE agent = ? AND ({clause}) ORDER BY id DESC LIMIT ?",
            (self.agent, *[f"%{t}%" for t in terms], limit))

    def search_history(self, query: str, limit: int = 5) -> list[dict]:
        """Cari di riwayat percakapan lama (semua sesi agen ini)."""
        terms = self._terms(query)
        if not terms:
            return []
        clause = " AND ".join("lower(msg) LIKE ?" for _ in terms[:3])
        rows = self.db.q(
            f"SELECT session, ts, msg FROM messages WHERE agent = ? AND {clause} "
            f"AND (msg LIKE '%\"role\": \"user\"%' OR msg LIKE '%\"role\": \"assistant\"%') "
            f"ORDER BY id DESC LIMIT ?",
            (self.agent, *[f"%{t}%" for t in terms[:3]], limit))
        return rows
