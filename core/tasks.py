"""Daftar tugas tim (backlog) yang dirapikan Manajer, dan kotak pesan antaragen.

Aturan (ditegakkan kode):
- Manajer (orkestrator) boleh menambah/mengubah tugas siapa pun dan mengatur prioritas.
- Agen lain hanya boleh menambah tugas untuk dirinya sendiri dan mengubah status/catatan tugas miliknya.
- Pesan antaragen mengikuti hierarki: satu tingkat ke atas/bawah; manajer boleh ke siapa saja.
"""
from __future__ import annotations

import time
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from . import org

STATUSES = ["backlog", "jalan", "nunggu_owner", "ide", "selesai", "batal"]
STATUS_LABEL = {"backlog": "Backlog", "jalan": "Sedang jalan", "nunggu_owner": "Nunggu owner", "ide": "Ide / nanti",
                "selesai": "Selesai", "batal": "Batal"}


class TaskError(Exception):
    pass


def _parse_due(due: str) -> str:
    due = (due or "").strip()
    if not due:
        return ""
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(due, fmt).strftime("%Y-%m-%d")
        except ValueError:
            pass
    raise TaskError("Format tenggat: YYYY-MM-DD")


class Tasks:
    def __init__(self, db, timezone: str = "Asia/Jakarta", on_change=None):
        self.db, self.tz = db, ZoneInfo(timezone)
        self.on_change = on_change or (lambda *a: None)

    def today(self) -> date:
        return datetime.now(self.tz).date()

    def get(self, tid: int) -> dict | None:
        r = self.db.q("SELECT * FROM tasks WHERE id=?", (int(tid),))
        return r[0] if r else None

    def add(self, title: str, by: str, owner: str = "", due: str = "", priority: int = 2, status: str = "backlog",
            client: str = "", note: str = "") -> dict:
        title = " ".join((title or "").split())
        if len(title) < 3:
            raise TaskError("Judul tugas terlalu pendek.")
        owner = owner or by
        if owner not in org.BY_SLUG and owner != "owner":
            raise TaskError(f"Pemilik tugas tidak dikenal: {owner}")
        if by != org.ORCHESTRATOR and by != "owner" and owner != by:
            raise TaskError("Hanya Manajer yang boleh membuat tugas untuk agen lain. Minta lewat Manajer.")
        if status not in STATUSES:
            raise TaskError(f"Status harus salah satu: {', '.join(STATUSES)}")
        pr = max(1, min(3, int(priority or 2)))
        now = time.time()
        cur = self.db.x("INSERT INTO tasks(title, owner, client, due, priority, status, note, created, updated, created_by) "
                        "VALUES (?,?,?,?,?,?,?,?,?,?)", (title[:200], owner, client[:80], _parse_due(due), pr, status, note[:1000], now, now, by))
        t = self.get(cur.lastrowid)
        self.on_change("add", t, by)
        return t

    def update(self, tid: int, by: str, **f) -> dict:
        t = self.get(tid)
        if not t:
            raise TaskError(f"Tugas #{tid} tidak ada.")
        manager = by in (org.ORCHESTRATOR, "owner")
        if not manager and t["owner"] != by:
            raise TaskError(f"Tugas #{tid} milik {t['owner']}. Hanya pemiliknya atau Manajer yang boleh mengubah.")
        changes = {}
        if f.get("status"):
            if f["status"] not in STATUSES:
                raise TaskError(f"Status harus salah satu: {', '.join(STATUSES)}")
            changes["status"] = f["status"]
            if f["status"] == "selesai":
                changes["done_ts"] = time.time()
        if f.get("note"):
            changes["note"] = ((t["note"] + "\n") if t["note"] else "") + f["note"][:500]
        for k in ("priority", "owner", "due", "title", "client"):
            if f.get(k) not in (None, ""):
                if not manager:
                    raise TaskError(f"Hanya Manajer yang boleh mengubah {k}.")
                v = f[k]
                if k == "priority":
                    v = max(1, min(3, int(v)))
                if k == "due":
                    v = _parse_due(v)
                if k == "owner" and v not in org.BY_SLUG and v != "owner":
                    raise TaskError(f"Agen tidak dikenal: {v}")
                changes[k] = v
        if not changes:
            raise TaskError("Tidak ada perubahan.")
        changes["updated"] = time.time()
        sets = ", ".join(f"{k}=?" for k in changes)
        self.db.x(f"UPDATE tasks SET {sets} WHERE id=?", (*changes.values(), int(tid)))
        t2 = self.get(tid)
        self.on_change("update", t2, by)
        return t2

    def list(self, owner: str = "", status: str = "", include_done: bool = False, limit: int = 200) -> list[dict]:
        sql, p = "SELECT * FROM tasks WHERE 1=1", []
        if owner:
            sql += " AND owner=?"
            p.append(owner)
        if status:
            sql += " AND status=?"
            p.append(status)
        elif not include_done:
            sql += " AND status NOT IN ('selesai','batal')"
        sql += " ORDER BY CASE WHEN due='' OR due IS NULL THEN 1 ELSE 0 END, due, priority, id LIMIT ?"
        p.append(limit)
        return self.db.q(sql, tuple(p))

    def board(self, days: int = 7) -> dict:
        """Kelompok untuk panel Backlog: deadline dekat, nunggu owner, ide, sedang jalan."""
        open_ = self.list()
        lim = (self.today() + timedelta(days=days)).isoformat()
        return {
            "deadline": [t for t in open_ if t["due"] and t["due"] <= lim and t["status"] not in ("ide",)],
            "nunggu_owner": [t for t in open_ if t["status"] == "nunggu_owner"],
            "ide": [t for t in open_ if t["status"] == "ide"],
            "jalan": [t for t in open_ if t["status"] == "jalan"],
            "backlog": [t for t in open_ if t["status"] == "backlog"],
            "total_open": len(open_),
        }

    @staticmethod
    def fmt(t: dict) -> str:
        due = f" · tenggat {t['due']}" if t.get("due") else ""
        pr = {1: "P1", 2: "P2", 3: "P3"}.get(t.get("priority") or 2, "P2")
        who = org.BY_SLUG.get(t["owner"], {}).get("alias", t["owner"])
        return f"#{t['id']} [{pr}] {t['title']} — {who} · {STATUS_LABEL.get(t['status'], t['status'])}{due}"


# ---------------------------------------------------------------- pesan antaragen
def can_message(src: str, dst: str) -> bool:
    if src == dst or dst not in org.BY_SLUG:
        return False
    if src == org.ORCHESTRATOR:
        return True
    return dst in org.delegation_targets(src) or src in org.delegation_targets(dst)


class Inbox:
    def __init__(self, db):
        self.db = db

    def send(self, src: str, dst: str, text: str, notify_owner: bool = False) -> int:
        if not can_message(src, dst):
            raise TaskError(f"{src} tidak boleh mengirim pesan langsung ke {dst} (ikuti hierarki; lintas divisi lewat Manajer).")
        text = (text or "").strip()
        if not text:
            raise TaskError("Isi pesan kosong.")
        cur = self.db.x("INSERT INTO inbox(ts, src, dst, text, status, reply, notify_owner) VALUES (?,?,?,?,?,?,?)",
                        (time.time(), src, dst, text[:4000], "baru", "", int(notify_owner)))
        return cur.lastrowid

    def unread(self, dst: str, mark: bool = True) -> list[dict]:
        rows = self.db.q("SELECT * FROM inbox WHERE dst=? AND status='baru' ORDER BY id LIMIT 20", (dst,))
        if mark and rows:
            self.db.x(f"UPDATE inbox SET status='dibaca' WHERE id IN ({','.join('?' * len(rows))})", tuple(r["id"] for r in rows))
        return rows

    def reply(self, mid: int, text: str) -> None:
        self.db.x("UPDATE inbox SET status='selesai', reply=? WHERE id=?", (text[:4000], mid))
