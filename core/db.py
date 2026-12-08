"""SQLite tunggal: riwayat percakapan, fakta memori (FTS5), antrean persetujuan, audit log."""
from __future__ import annotations

import sqlite3
import threading
import time
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS messages(
  id INTEGER PRIMARY KEY AUTOINCREMENT, agent TEXT, session TEXT, ts REAL, msg TEXT);
CREATE INDEX IF NOT EXISTS idx_messages ON messages(agent, session, id);
CREATE TABLE IF NOT EXISTS facts(
  id INTEGER PRIMARY KEY AUTOINCREMENT, agent TEXT, ts REAL, text TEXT, tags TEXT);
CREATE INDEX IF NOT EXISTS idx_facts ON facts(agent);
CREATE TABLE IF NOT EXISTS approvals(
  id INTEGER PRIMARY KEY AUTOINCREMENT, agent TEXT, session TEXT, tool TEXT, args TEXT,
  summary TEXT, status TEXT, created REAL, decided REAL, decided_by TEXT, result TEXT);
CREATE TABLE IF NOT EXISTS audit(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, agent TEXT, session TEXT, event TEXT, detail TEXT);
CREATE TABLE IF NOT EXISTS cases(
  id TEXT PRIMARY KEY, seq INTEGER, tenant_id TEXT, title TEXT, objective TEXT, budget_limit REAL, owner TEXT,
  status TEXT, resume_status TEXT, created REAL, updated REAL, status_since REAL, active_since REAL);
CREATE TABLE IF NOT EXISTS artifacts(
  id INTEGER PRIMARY KEY AUTOINCREMENT, case_id TEXT, type TEXT, version TEXT, vnum INTEGER, producer TEXT,
  division TEXT, summary TEXT, body TEXT, input_ids TEXT, assumptions TEXT, evidence TEXT, confidence REAL,
  classification TEXT, objective_id TEXT, critical_open INTEGER, status TEXT, review_by TEXT, review_note TEXT,
  reviewed REAL, content_hash TEXT, idem_key TEXT, created REAL);
CREATE UNIQUE INDEX IF NOT EXISTS idx_art_idem ON artifacts(idem_key);
CREATE INDEX IF NOT EXISTS idx_art_case ON artifacts(case_id, type, vnum);
CREATE TABLE IF NOT EXISTS case_gates(
  id INTEGER PRIMARY KEY AUTOINCREMENT, case_id TEXT, gate TEXT, versions TEXT, budget REAL,
  approved_by TEXT, ts REAL, expires REAL);
CREATE TABLE IF NOT EXISTS tasks(
  id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT, owner TEXT, client TEXT, due TEXT, priority INTEGER,
  status TEXT, note TEXT, created REAL, updated REAL, created_by TEXT, done_ts REAL);
CREATE INDEX IF NOT EXISTS idx_tasks ON tasks(status, due);
CREATE TABLE IF NOT EXISTS inbox(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, src TEXT, dst TEXT, text TEXT, status TEXT, reply TEXT, notify_owner INTEGER);
CREATE INDEX IF NOT EXISTS idx_inbox ON inbox(dst, status);
CREATE TABLE IF NOT EXISTS llm_usage(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, agent TEXT, provider TEXT, model TEXT, tin INTEGER, tout INTEGER);
CREATE INDEX IF NOT EXISTS idx_usage ON llm_usage(ts);
CREATE TABLE IF NOT EXISTS activity(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, agent TEXT, kind TEXT, public TEXT, private TEXT);
CREATE INDEX IF NOT EXISTS idx_activity ON activity(agent, ts);
CREATE TABLE IF NOT EXISTS meetings(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, kind TEXT, summary TEXT, reports TEXT, note_path TEXT);
CREATE TABLE IF NOT EXISTS incidents(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, agent TEXT, kind TEXT, detail TEXT, resolved REAL);
CREATE TABLE IF NOT EXISTS case_log(
  id INTEGER PRIMARY KEY AUTOINCREMENT, case_id TEXT, ts REAL, actor TEXT, event TEXT, detail TEXT);
CREATE TABLE IF NOT EXISTS connections(
  id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, provider TEXT NOT NULL, api_key TEXT NOT NULL,
  base_url TEXT DEFAULT '', active INTEGER DEFAULT 1, created REAL, updated REAL);
CREATE TABLE IF NOT EXISTS whatsapp_chats(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, remote_jid TEXT, phone TEXT, name TEXT,
  incoming_text TEXT, reply_text TEXT, agent TEXT, status TEXT);
CREATE INDEX IF NOT EXISTS idx_wa_chats ON whatsapp_chats(remote_jid, ts);
CREATE TABLE IF NOT EXISTS crm_contacts(
  remote_jid TEXT PRIMARY KEY,
  phone TEXT,
  name TEXT,
  status TEXT DEFAULT 'inquiry',
  reply_mode TEXT DEFAULT 'ai',
  applied_position TEXT DEFAULT '',
  notes TEXT DEFAULT '',
  last_message TEXT DEFAULT '',
  last_ts REAL DEFAULT 0,
  created_at REAL,
  updated_at REAL
);
CREATE INDEX IF NOT EXISTS idx_crm_status ON crm_contacts(status, reply_mode);
"""


class DB:
    def __init__(self, path: Path | str):
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.conn = sqlite3.connect(str(path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        with self.lock:
            self.conn.execute("PRAGMA journal_mode=WAL")
            self.conn.executescript(SCHEMA)
            self.fts = self._init_fts()
            self._init_crm()

    def _init_crm(self) -> None:
        try:
            self.conn.execute("""
                INSERT OR IGNORE INTO crm_contacts(remote_jid, phone, name, status, reply_mode, applied_position, notes, last_message, last_ts, created_at, updated_at)
                SELECT 
                  w.remote_jid,
                  w.phone,
                  w.name,
                  'inquiry' as status,
                  'ai' as reply_mode,
                  '' as applied_position,
                  '' as notes,
                  w.incoming_text as last_message,
                  w.ts as last_ts,
                  w.ts as created_at,
                  w.ts as updated_at
                FROM whatsapp_chats w
                WHERE w.status != 'ignored_unrelated' AND w.remote_jid NOT IN (SELECT remote_jid FROM crm_contacts)
                GROUP BY w.remote_jid
                ORDER BY w.id DESC
            """)
            self.conn.commit()
        except Exception:
            pass

    def _init_fts(self) -> bool:
        try:
            self.conn.execute("CREATE VIRTUAL TABLE IF NOT EXISTS facts_fts USING fts5(text, tags)")
            return True
        except sqlite3.OperationalError:
            return False  # SQLite tanpa FTS5 -> pakai LIKE

    def q(self, sql: str, params: tuple = ()) -> list[dict]:
        with self.lock:
            return [dict(r) for r in self.conn.execute(sql, params).fetchall()]

    def x(self, sql: str, params: tuple = ()) -> sqlite3.Cursor:
        with self.lock:
            cur = self.conn.execute(sql, params)
            self.conn.commit()
            return cur

    def audit(self, agent: str, session: str, event: str, detail: str = "") -> None:
        self.x(
            "INSERT INTO audit(ts, agent, session, event, detail) VALUES (?,?,?,?,?)",
            (time.time(), agent, session, event, detail[:2000]),
        )
