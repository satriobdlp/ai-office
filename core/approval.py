"""Antrean persetujuan manusia (human-in-the-loop) untuk aksi berdampak."""
from __future__ import annotations

import json
import time

from .db import DB


class Approvals:
    def __init__(self, db: DB):
        self.db = db

    def create(self, agent: str, session: str, tool: str, args: dict) -> int:
        summary = f"{tool}({json.dumps(args, ensure_ascii=False)[:400]})"
        cur = self.db.x(
            "INSERT INTO approvals(agent, session, tool, args, summary, status, created) VALUES (?,?,?,?,?,?,?)",
            (agent, session, tool, json.dumps(args, ensure_ascii=False), summary, "pending", time.time()))
        return cur.lastrowid

    def get(self, aid: int) -> dict | None:
        rows = self.db.q("SELECT * FROM approvals WHERE id = ?", (aid,))
        if not rows:
            return None
        d = rows[0]
        d["args"] = json.loads(d["args"] or "{}")
        return d

    def pending(self, agent: str | None = None) -> list[dict]:
        if agent:
            rows = self.db.q("SELECT * FROM approvals WHERE status='pending' AND agent=? ORDER BY id", (agent,))
        else:
            rows = self.db.q("SELECT * FROM approvals WHERE status='pending' ORDER BY id")
        return rows

    def recent(self, limit: int = 50) -> list[dict]:
        return self.db.q("SELECT * FROM approvals ORDER BY id DESC LIMIT ?", (limit,))

    def claim(self, aid: int, status: str, by: str) -> bool:
        """Ubah pending -> status secara atomik. False bila sudah diputuskan (cegah eksekusi ganda)."""
        cur = self.db.x("UPDATE approvals SET status=?, decided=?, decided_by=? WHERE id=? AND status='pending'",
                        (status, time.time(), by, aid))
        return cur.rowcount == 1

    def set_result(self, aid: int, result: str) -> None:
        self.db.x("UPDATE approvals SET result=? WHERE id=?", (result[:4000], aid))
