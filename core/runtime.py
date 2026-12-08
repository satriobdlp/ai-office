"""Runtime: menyatukan semua agen, database, LLM, persetujuan, delegasi, vault, tugas, pesan, event bus, dan pengiriman."""
from __future__ import annotations

import contextvars
import threading
import time
import uuid
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Callable
from zoneinfo import ZoneInfo

from . import org
from .agent import Agent, RunResult
from .approval import Approvals
from .config import ROOT, Settings, load_agents
from .db import DB
from .events import EventBus
from .llm import LLM, ProviderConfig
from .skills import SkillLibrary
from .tasks import Inbox, Tasks
from .vault import Vault
from .workflow import Workflow

MAX_DELEGATION_DEPTH = 2
PALETTE = ["#e07a5f", "#3d85c6", "#6aa84f", "#b45fa8", "#e0a84a", "#4aa3a3", "#c0504d", "#7a7fd0"]
_DEPTH: contextvars.ContextVar[int] = contextvars.ContextVar("delegation_depth", default=0)
WORKING = ("thinking", "tool", "delegating")


class Runtime:
    def __init__(self, settings: Settings, llm=None):
        self.settings = settings
        self.tz = ZoneInfo(settings.timezone)
        self.db = DB(settings.db_path)
        self.llm = llm or LLM(providers=ProviderConfig.from_env(settings.base_url, settings.api_key))
        from . import connections
        connections.init_db(self.db)
        if not llm:
            connections.sync_to_runtime(self)
        self.approvals = Approvals(self.db)
        self.bus = EventBus()
        self.bus.pending_fn = lambda agent: len(self.approvals.pending(agent))
        self.bus.sink = self._persist_activity
        self.wf = Workflow(self.db, on_event=self._wf_event)
        self.bus.cases_fn = lambda: self.wf.list_cases()[:30]
        self.vault = Vault(settings.vault_path(), self.db, settings.timezone)
        self.library = SkillLibrary(ROOT / "skills_shared", self.vault.root / "SOP", self.db)
        self.tasks = Tasks(self.db, settings.timezone, on_change=self._task_changed)
        self.inbox = Inbox(self.db)
        self.scheduler = None                                            # diisi oleh core.scheduler
        self.meeting: dict = {"active": False}
        self.senders: dict[str, Callable[[str, int, str], None]] = {}   # channel -> fn(agent, chat_id, text)
        self.announcers: list[Callable[[str, str, dict], None]] = []    # fn(agent, session, approval)
        self._locks: dict[tuple, threading.Lock] = defaultdict(threading.Lock)
        self._alerted: dict[str, float] = {}
        self.agents: dict[str, Agent] = {}
        for i, cfg in enumerate(load_agents(settings)):
            self.agents[cfg.name] = Agent(cfg, self)
            color = cfg.office_color or org.DIVISIONS.get(cfg.division, {}).get("color") or PALETTE[i % len(PALETTE)]
            self.bus.register(cfg.name, cfg.title, color, cfg.division, cfg.role, cfg.alias)
        self.orchestrator = next((n for n, a in self.agents.items() if a.cfg.role == "orchestrator"),
                                 next(iter(self.agents), ""))
        for name in self.agents:   # status awal: ada persetujuan tertunda dari sebelum restart?
            self.bus.settle(name)
        if not llm:
            connections.sync_to_runtime(self)

    def alias(self, slug: str) -> str:
        a = self.agents.get(slug)
        return a.cfg.alias if a else ("Owner" if slug == "owner" else slug)

    # ---------- LLM + pencatatan token ----------
    def llm_chat(self, agent: str, messages: list[dict], tools=None, model: str = "") -> dict:
        reply = self.llm.chat(messages, tools=tools, model=model)
        u = reply.get("usage") or {}
        if u.get("in") or u.get("out"):
            self.db.x("INSERT INTO llm_usage(ts, agent, provider, model, tin, tout) VALUES (?,?,?,?,?,?)",
                      (time.time(), agent, reply.get("provider", ""), reply.get("model", model), int(u.get("in", 0)), int(u.get("out", 0))))
        return reply

    def day_start(self) -> float:
        n = datetime.now(self.tz)
        return n.replace(hour=0, minute=0, second=0, microsecond=0).timestamp()

    def counters(self) -> dict:
        """Angka hari ini per agen: aksi (tool), token, aktivitas terakhir."""
        t0 = self.day_start()
        out = {n: {"actions": 0, "tin": 0, "tout": 0, "last": 0} for n in self.agents}
        for r in self.db.q("SELECT agent, COUNT(*) n, MAX(ts) last FROM audit WHERE event='tool' AND ts>=? GROUP BY agent", (t0,)):
            if r["agent"] in out:
                out[r["agent"]].update(actions=r["n"], last=r["last"] or 0)
        for r in self.db.q("SELECT agent, SUM(tin) i, SUM(tout) o FROM llm_usage WHERE ts>=? GROUP BY agent", (t0,)):
            if r["agent"] in out:
                out[r["agent"]].update(tin=r["i"] or 0, tout=r["o"] or 0)
        return out

    # ---------- log aktivitas (dibaca kantor 3D & rapat) ----------
    def _persist_activity(self, item: dict) -> None:
        self.db.x("INSERT INTO activity(ts, agent, kind, public, private) VALUES (?,?,?,?,?)",
                  (item["ts"], item.get("agent", ""), item.get("kind", ""), item.get("public", "")[:300], item.get("private", "")[:600]))
        if item.get("kind") in ("error",):
            self.vault.log(self.alias(item.get("agent", "")), f"⚠ {item.get('private', '')}")

    def _task_changed(self, what: str, t: dict, by: str) -> None:
        self.bus.feed_item("task_list", by if by in self.agents else self.orchestrator,
                           "Merapikan daftar tugas", f"{'Menambah' if what == 'add' else 'Mengubah'} tugas #{t['id']}: {t['title'][:80]} ({t['status']})")
        if what == "update" and t["status"] == "selesai":
            self.vault.log(self.alias(t["owner"]), f"✅ selesai tugas #{t['id']} {t['title'][:120]}")

    # ---------- alur kerja -> tampilan & notifikasi ----------
    def _wf_event(self, kind: str, agent: str, case_id: str, public: str, private: str) -> None:
        self.bus.feed_item(kind, agent, public, private)
        if kind == "case":
            c = self.wf.get_case(case_id)
            if c:
                self.bus.case_update(c["id"], c["status"], c["title"])
        if kind == "escalation" and self.orchestrator:
            self.notify_owner(self.orchestrator, f"ESKALASI | {private}")

    # ---------- percakapan ----------
    def chat(self, agent_name: str, session: str, text: str) -> RunResult:
        if agent_name not in self.agents:
            raise KeyError(f"Agen '{agent_name}' tidak ada")
        with self._locks[(agent_name, session)]:  # satu sesi diproses berurutan
            res = self.agents[agent_name].run(session, text)
        for aid in res.pending:
            self.announce(agent_name, session, aid)
        return res

    def reset(self, agent_name: str, session: str) -> None:
        self.agents[agent_name].reset_session(session)

    # ---------- delegasi antar-agen (sinkron) ----------
    def delegate(self, src: str, dst: str, task: str) -> str:
        """Agen `src` meminta `dst` mengerjakan sub-tugas. Dibatasi allowlist dan kedalaman 2."""
        cfg = self.agents[src].cfg
        if dst == src or dst not in self.agents:
            return f"ERROR: agen '{dst}' tidak ada. Pilihan: {', '.join(cfg.can_delegate_to) or '(tidak ada)'}"
        if dst not in cfg.can_delegate_to:
            self.db.audit(src, "deleg", "delegation_denied", f"-> {dst}")
            return f"ERROR: {src} tidak diizinkan mendelegasikan ke '{dst}'. Pilihan: {', '.join(cfg.can_delegate_to) or '(tidak ada)'}"
        depth = _DEPTH.get()
        if depth >= MAX_DELEGATION_DEPTH:
            return f"ERROR: batas delegasi {MAX_DELEGATION_DEPTH} tingkat tercapai. Kerjakan sendiri atau laporkan ke atasan."
        token = _DEPTH.set(depth + 1)
        try:
            self.bus.handoff(src, dst, task)
            self.db.audit(src, "deleg", "delegation", f"{src} -> {dst} (tingkat {depth + 1}): {task[:300]}")
            session = f"deleg:{src}:{uuid.uuid4().hex[:8]}"
            src_name = self.alias(src)
            res = self.chat(dst, session,
                            f"[Delegasi dari {src_name}] {task}\n\nJawab ringkas dan faktual untuk dipakai {src_name} melanjutkan pekerjaannya. "
                            "Jangan menghubungi pihak luar.")
            out = res.text or "(tidak ada jawaban)"
            if res.pending:
                out += f"\n(Catatan: {dst} menunggu persetujuan atasan {', '.join('#' + str(i) for i in res.pending)}; hasil akhirnya belum final.)"
            return out
        finally:
            _DEPTH.reset(token)

    # ---------- pesan antaragen (asinkron) ----------
    def send_message(self, src: str, dst: str, text: str, work_now: bool = False, notify_owner: bool = False) -> int:
        mid = self.inbox.send(src, dst, text, notify_owner)
        self.bus.handoff(src, dst, text, verb="Mengirim pesan ke")
        self.db.audit(src, "inbox", "message", f"#{mid} -> {dst}: {text[:200]}")
        if work_now:
            self.inbox.unread(dst)   # langsung dikerjakan; tidak perlu muncul lagi di briefing
            th = threading.Thread(target=self._work_message, args=(mid, src, dst, text, notify_owner), daemon=True)
            th.start()
        return mid

    def _work_message(self, mid: int, src: str, dst: str, text: str, notify_owner: bool) -> None:
        try:
            res = self.chat(dst, f"inbox:{src}:{mid}", f"[Pesan #{mid} dari {self.alias(src)}] {text}\n\n"
                                                       "Kerjakan, lalu tulis hasilnya ringkas untuk pengirim.")
            out = res.text or "(tidak ada jawaban)"
        except Exception as e:  # noqa: BLE001
            out = f"Gagal mengerjakan pesan: {type(e).__name__}: {e}"
        self.inbox.reply(mid, out)
        try:
            self.inbox.send(dst, src, f"[Balasan pesan #{mid}] {out}") if dst != src else None
        except Exception:  # noqa: BLE001 - hierarki selalu mengizinkan balasan ke pengirim
            self.db.x("INSERT INTO inbox(ts, src, dst, text, status, reply, notify_owner) VALUES (?,?,?,?,?,?,?)",
                      (time.time(), dst, src, f"[Balasan pesan #{mid}] {out}"[:4000], "baru", "", 0))
        if notify_owner:
            self.notify_owner(dst, f"Hasil pesan #{mid} dari {self.alias(src)}:\n{out}")

    # ---------- pengawasan tim ----------
    def team_health(self) -> list[dict]:
        now = time.time()
        rows = []
        with self.bus.lock:
            states = {n: dict(s) for n, s in self.bus.state.items()}
        for n, st in states.items():
            mins = (now - st["since"]) / 60
            flag = ""
            if st["status"] in WORKING and mins >= self.settings.watchdog_menit:
                flag = "macet"
            elif st["status"] == "error":
                flag = "error"
            rows.append({"agent": n, "status": st["status"], "minutes": mins, "flag": flag, "text": st["private"]})
        return rows

    def team_health_text(self) -> str:
        rows = self.team_health()
        bad = [r for r in rows if r["flag"]]
        work = [r for r in rows if r["status"] in WORKING + ("waiting_approval", "chatting") and not r["flag"]]
        pend = self.approvals.pending()
        inc = self.db.q("SELECT * FROM incidents WHERE resolved IS NULL ORDER BY id DESC LIMIT 10")
        lines = [f"Tim: {len(rows)} agen · {len(work)} bekerja · {len(bad)} bermasalah · {len(pend)} persetujuan menunggu"]
        lines += [f"⚠ {self.alias(r['agent'])}: {r['flag'].upper()} {r['minutes']:.0f} menit — {r['text'][:100]}" for r in bad]
        lines += [f"▶ {self.alias(r['agent'])}: {r['text'][:100]} ({r['minutes']:.0f} mnt)" for r in work]
        lines += [f"⏸ persetujuan #{p['id']} {self.alias(p['agent'])}: {p['summary'][:80]}" for p in pend[:8]]
        lines += [f"• insiden #{i['id']} {self.alias(i['agent'])} {i['kind']}: {i['detail'][:80]}" for i in inc]
        return "\n".join(lines)

    def watchdog(self) -> list[dict]:
        """Dijalankan berkala (0 token). Agen macet/error dilaporkan sekali per kejadian ke owner lewat Manajer."""
        found = []
        for r in self.team_health():
            key = f"{r['agent']}:{r['flag']}"
            if not r["flag"]:
                for k in [k for k in self._alerted if k.startswith(r["agent"] + ":")]:
                    self._alerted.pop(k, None)
                    self.db.x("UPDATE incidents SET resolved=? WHERE agent=? AND resolved IS NULL", (time.time(), r["agent"]))
                continue
            if key in self._alerted:
                continue
            self._alerted[key] = time.time()
            detail = f"{r['minutes']:.0f} menit di status '{r['status']}': {r['text'][:160]}"
            self.db.x("INSERT INTO incidents(ts, agent, kind, detail) VALUES (?,?,?,?)", (time.time(), r["agent"], r["flag"], detail))
            self.bus.feed_item("watchdog", self.orchestrator, f"{self.alias(r['agent'])} {r['flag']}", f"Pengawas: {self.alias(r['agent'])} {r['flag']} — {detail}")
            self.vault.log("Pengawas", f"⚠ {self.alias(r['agent'])} {r['flag']} — {detail}")
            if self.orchestrator:
                self.notify_owner(self.orchestrator, f"⚠ Pengawas: {self.alias(r['agent'])} {r['flag'].upper()} ({detail}). "
                                                     f"Balas pesan ini bila perlu tindakan, mis. 'reset {r['agent']}'.")
            found.append(r)
        return found

    # ---------- rapat ----------
    def run_meeting(self, kind: str, send: bool = True) -> dict:
        from .rapat import run_meeting
        return run_meeting(self, kind, send=send)

    def trigger_office_action(self, agent: str, spot: str, text: str = "", duration: int = 60) -> dict:
        spot = (spot or "cat").lower().strip()
        SPOT_MAP = {
            "kucing": "cat", "cat": "cat", "mochi": "cat",
            "kopi": "coffee", "coffee": "coffee", "bar": "coffee", "pantry": "coffee",
            "sofa": "sofa", "lounge": "sofa",
            "beanbag": "beanbag", "bean bag": "beanbag", "pizza": "beanbag",
            "jendela": "window", "window": "window", "pemandangan": "window",
            "papan": "board", "board": "board", "jadwal": "board",
            "meja": "desk", "desk": "desk", "pos": "desk", "kursi": "desk",
        }
        resolved_spot = SPOT_MAP.get(spot, "cat")
        if not text:
            TEXT_MAP = {
                "cat": "Main sama Mochi",
                "coffee": "Ngopi di bar",
                "sofa": "Santai di sofa",
                "beanbag": "Santai di bean bag",
                "window": "Lihat pemandangan",
                "board": "Cek papan tugas",
                "desk": "Kembali ke meja",
            }
            text = TEXT_MAP.get(resolved_spot, "Aksi kantor")

        self.bus.office_action(agent, resolved_spot, text, duration)
        return {"ok": True, "agent": agent, "spot": resolved_spot, "text": text, "duration": duration}

    # ---------- persetujuan ----------
    def announce(self, agent_name: str, session: str, aid: int) -> None:
        row = self.approvals.get(aid)
        for fn in self.announcers:
            try:
                fn(agent_name, session, row)
            except Exception as e:  # noqa: BLE001
                self.db.audit(agent_name, session, "announce_error", str(e))

    def decide(self, aid: int, approve: bool, by: str) -> RunResult | str:
        row = self.approvals.get(aid)
        if not row:
            return f"Permintaan #{aid} tidak ditemukan."
        if not self.approvals.claim(aid, "approved" if approve else "rejected", by):
            return f"Permintaan #{aid} sudah diputuskan sebelumnya."
        agent = self.agents[row["agent"]]
        if approve:
            out = agent.execute_tool(row["tool"], row["args"], approver=by)
            self.approvals.set_result(aid, out)
            self.db.audit(row["agent"], row["session"], "approval_approved", f"#{aid} oleh {by}: {row['summary']}")
            note = f"[SISTEM] Permintaan #{aid} ({row['tool']}) DISETUJUI oleh {by}. Hasil eksekusi:\n{out}\nLanjutkan tugas dan laporkan hasilnya."
        else:
            self.db.audit(row["agent"], row["session"], "approval_rejected", f"#{aid} oleh {by}: {row['summary']}")
            note = f"[SISTEM] Permintaan #{aid} ({row['tool']}) DITOLAK oleh {by}. Jangan ulangi tanpa instruksi baru. Tanyakan alternatifnya bila perlu."
        res = self.chat(row["agent"], row["session"], note)
        self.deliver(row["agent"], row["session"], res.text)
        return res

    # ---------- pengiriman ----------
    def deliver(self, agent_name: str, session: str, text: str) -> None:
        """Kirim teks ke tempat sesi berasal (Telegram) atau ke semua pemilik (sesi terjadwal/delegasi)."""
        if not text:
            return
        if session.startswith("telegram:") and "telegram" in self.senders:
            self.senders["telegram"](agent_name, int(session.split(":", 1)[1]), text)
        elif session.startswith(("cron:", "deleg:")):
            self.notify_owner(agent_name, text)

    @property
    def owner_chat_id(self) -> int | None:
        if self.settings.telegram_owner_id:
            return self.settings.telegram_owner_id
        if self.orchestrator and self.orchestrator in self.agents:
            ids = self.agents[self.orchestrator].cfg.allowed_chat_ids
            if ids:
                return ids[0]
        return None

    def notify_owner(self, agent_name: str, text: str) -> None:
        send = self.senders.get("telegram")
        if not send:
            return
        oid = self.owner_chat_id
        if oid:
            send(agent_name, oid, text)
            return
        ag = self.agents.get(agent_name)
        ids = (ag.cfg.allowed_chat_ids if ag else []) or (
            self.agents[self.orchestrator].cfg.allowed_chat_ids if self.orchestrator else [])
        for cid in ids:
            send(agent_name, cid, text)

    @staticmethod
    def ram_free() -> str:
        try:
            info = dict(line.split(":", 1) for line in Path("/proc/meminfo").read_text().splitlines() if ":" in line)
            kb = int(info["MemAvailable"].split()[0])
            return f"{kb / 1048576:.1f}G" if kb > 1048576 else f"{kb / 1024:.0f}M"
        except Exception:  # noqa: BLE001
            return "-"
