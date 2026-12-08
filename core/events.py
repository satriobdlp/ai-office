"""Event bus: status live setiap karyawan AI untuk Virtual Office.

Dua tingkat teks:
- publik : hanya label umum ("Membaca Google Sheets"). Aman untuk link tim lihat-saja.
- privat : tambahan detail (cuplikan tugas/argumen). HANYA untuk pemilik yang sudah login.
Isi pesan pengguna, argumen tool, dan jawaban tidak pernah masuk ke teks publik.
"""
from __future__ import annotations

import queue
import threading
import time
from collections import defaultdict, deque
from typing import Callable

TOOL_LABELS = {
    "baca_file": "Membaca file kerja",
    "tulis_file": "Menulis dokumen/laporan",
    "daftar_file": "Melihat daftar file",
    "simpan_memori": "Menyimpan catatan ke memori",
    "cari_memori": "Mencari di memori",
    "memori_utama_tambah": "Memperbarui memori utama",
    "memori_utama_ganti": "Merapikan memori utama",
    "cari_riwayat": "Mencari di riwayat percakapan",
    "baca_skill": "Membaca SOP/skill",
    "http_get": "Membuka halaman web",
    "kirim_notifikasi": "Mengirim notifikasi ke atasan",
    "jalankan_shell": "Menjalankan perintah",
    "sheets_baca": "Membaca Google Sheets",
    "sheets_tambah_baris": "Menyiapkan input ke Google Sheets",
    "delegasi_ke": "Meminta bantuan rekan kerja",
    "case_buat": "Membuka case baru",
    "case_lihat": "Memeriksa status case",
    "case_daftar": "Meninjau daftar case",
    "case_pindah_status": "Memindahkan status case",
    "serahkan_artefak": "Menyusun & menyerahkan artefak",
    "tinjau_artefak": "Meninjau artefak",
    "baca_artefak": "Membaca artefak",
    "daftar_artefak": "Melihat daftar artefak",
    "ajukan_gerbang": "Mengajukan gerbang persetujuan",
    "briefing": "Membaca catatan Obsidian",
    "vault_cari": "Mencari di catatan Obsidian",
    "vault_baca": "Membaca catatan Obsidian",
    "vault_catat": "Menulis catatan Obsidian",
    "catat_keputusan": "Mencatat keputusan",
    "cari_skill": "Mencari SOP",
    "simpan_skill": "Menyusun SOP baru",
    "catat_pelajaran": "Mencatat pelajaran",
    "daftar_draf_skill": "Meninjau usulan SOP",
    "setujui_skill": "Meninjau usulan SOP",
    "tugas_tambah": "Merapikan daftar tugas",
    "tugas_ubah": "Merapikan daftar tugas",
    "tugas_daftar": "Melihat daftar tugas",
    "kirim_pesan": "Mengirim pesan ke rekan",
    "cek_tim": "Mengecek kondisi tim",
    "buat_docx": "Membuat dokumen Word (.docx)",
    "buat_xlsx": "Membuat spreadsheet Excel (.xlsx)",
    "cari_web": "Mencari informasi di internet",
    "tonton_youtube": "Menonton & membedah video YouTube",
    "baca_link_sosmed": "Membaca postingan media sosial",
    "sinkron_gdrive": "Sinkronisasi ke Google Drive",
    "aksi_kantor": "Aksi fisik di kantor 3D",
}
# Kategori animasi (kasar, aman untuk mode tim): menentukan layar monitor & pose di kantor 3D.
TOOL_ACT = {
    "baca_file": "code", "tulis_file": "code", "daftar_file": "code", "jalankan_shell": "terminal",
    "buat_docx": "doc", "buat_xlsx": "sheet",
    "http_get": "browse", "cari_web": "browse", "tonton_youtube": "browse", "baca_link_sosmed": "browse",
    "sheets_baca": "sheet", "sheets_tambah_baris": "sheet",
    "serahkan_artefak": "doc", "baca_artefak": "doc", "daftar_artefak": "doc", "tinjau_artefak": "review",
    "case_buat": "plan", "case_lihat": "plan", "case_daftar": "plan", "case_pindah_status": "plan", "ajukan_gerbang": "plan",
    "tugas_tambah": "plan", "tugas_ubah": "plan", "tugas_daftar": "plan", "cek_tim": "plan",
    "briefing": "notes", "vault_cari": "notes", "vault_baca": "notes", "vault_catat": "notes", "catat_keputusan": "notes",
    "catat_pelajaran": "notes", "simpan_memori": "notes", "cari_memori": "notes", "memori_utama_tambah": "notes",
    "memori_utama_ganti": "notes", "cari_riwayat": "notes",
    "baca_skill": "sop", "cari_skill": "sop", "simpan_skill": "sop", "daftar_draf_skill": "sop", "setujui_skill": "sop",
    "kirim_notifikasi": "phone", "kirim_pesan": "talk", "delegasi_ke": "talk",
}
ADS_WORDS = ("iklan", "ads", "meta", "campaign", "kampanye", "cpl", "cpc", "roas", "boncos", "adset", "google ads")


def act_for(tool_name: str, args_brief: str, division: str) -> str:
    act = TOOL_ACT.get(tool_name, "work")
    low = (args_brief or "").lower()
    if act in ("browse", "sheet", "doc", "work") and (division == "distribusi" or any(w in low for w in ADS_WORDS)):
        return "ads"
    return act
SOURCES = {"telegram": "Telegram", "web": "Dashboard", "cron": "Jadwal", "deleg": "rekan kerja", "cli": "Terminal", "wa": "WhatsApp"}


def snip(text: str, n: int = 100) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= n else text[: n - 1] + "…"


class EventBus:
    FEED_MAX = 150

    def __init__(self):
        self.lock = threading.RLock()
        self.meta: dict[str, dict] = {}          # nama -> {title, color}
        self.state: dict[str, dict] = {}
        self.feed: deque = deque(maxlen=self.FEED_MAX)
        self.subs: set[queue.Queue] = set()
        self.busy: dict[str, int] = defaultdict(int)
        self.pending_fn: Callable[[str], int] = lambda agent: 0
        self.cases_fn: Callable[[], list[dict]] = lambda: []
        self.sink: Callable[[dict], None] = lambda item: None     # simpan log aktivitas (DB)
        self.meeting: dict = {"active": False}
        self._seq = 0

    # ---------- registrasi ----------
    def register(self, name: str, title: str, color: str = "", division: str = "", role: str = "sub", alias: str = "") -> None:
        with self.lock:
            self.meta[name] = {"title": title, "color": color, "division": division, "role": role,
                               "alias": alias or title.split(" — ")[0]}
            self.state[name] = {"status": "idle", "public": "Siap bekerja", "private": "Siap bekerja",
                                "since": time.time(), "to": None, "act": "idle"}

    # ---------- internal ----------
    def _push(self, ev: dict) -> None:
        with self.lock:
            self._seq += 1
            ev["id"], ev["ts"] = self._seq, time.time()
            for q in list(self.subs):
                if q.qsize() > 500:          # klien lambat/mati: lepaskan
                    self.subs.discard(q)
                else:
                    q.put_nowait(ev)

    def set_status(self, agent: str, status: str, public: str, private: str | None = None, to: str | None = None,
                   act: str = "") -> None:
        with self.lock:
            if agent not in self.state:
                return
            st = {"status": status, "public": public, "private": private or public,
                  "since": time.time(), "to": to, "act": act or {"thinking": "think", "delegating": "talk", "waiting_approval": "wait",
                                                                  "chatting": "phone", "error": "error", "idle": "idle"}.get(status, "work")}
            self.state[agent] = st
            self._push({"type": "status", "agent": agent, **st})

    def feed_item(self, kind: str, agent: str, public: str, private: str | None = None, to: str | None = None) -> None:
        with self.lock:
            item = {"type": "feed", "kind": kind, "agent": agent, "public": public,
                    "private": private or public, "to": to, "ts": time.time()}
            self.feed.append(item)
            self._push(dict(item))
        try:
            self.sink(item)
        except Exception:  # noqa: BLE001 - log tidak boleh menjatuhkan agen
            pass

    def case_update(self, case_id: str, status: str, title: str) -> None:
        """Perubahan status case. Judul case bisa memuat nama klien: hanya untuk pemilik."""
        self._push({"type": "case", "case_id": case_id, "case_status": status, "title": title})

    def office_action(self, agent: str, spot: str, text: str = "", duration: int = 60) -> None:
        """Picu aksi fisik avatar agen di kantor 3D (misal: pergi ke Mochi kucing, kopi, sofa)."""
        with self.lock:
            ev = {"type": "office_action", "agent": agent, "spot": spot, "text": text, "duration": duration}
            self._push(ev)

    # ---------- dipanggil agent loop ----------
    def begin(self, agent: str, session: str, text: str) -> None:
        src = SOURCES.get(session.split(":", 1)[0], "sistem")
        with self.lock:
            self.busy[agent] += 1
        clean_text = text
        if "User Request: " in clean_text:
            clean_text = clean_text.split("User Request: ", 1)[-1].strip()

        if src in ("Dashboard", "Telegram"):
            self.feed_item("user", agent, f"Pesan ({src})", f"You → {agent.upper()}: \"{snip(clean_text, 100)}\"")
        else:
            self.feed_item("task", agent,
                           "Menjalankan tugas terjadwal" if src == "Jadwal" else f"Menerima tugas baru ({src})",
                           f"Tugas dari {src}: {snip(clean_text)}")
        self.set_status(agent, "thinking", "Memikirkan tugas", f"Memikirkan: {snip(clean_text, 70)}")

    def thinking(self, agent: str) -> None:
        self.set_status(agent, "thinking", "Memikirkan langkah berikutnya")

    def tool(self, agent: str, tool_name: str, args_brief: str = "") -> None:
        label = TOOL_LABELS.get(tool_name, "Memakai alat")
        if (args_brief or "").strip() in ("{}", "null"):
            args_brief = ""
        act = act_for(tool_name, args_brief, self.meta.get(agent, {}).get("division", ""))
        self.set_status(agent, "tool", label, f"{label}" + (f" ({snip(args_brief, 60)})" if args_brief else ""), act=act)
        self.feed_item("tool", agent, label, f"{label}" + (f": {snip(args_brief, 80)}" if args_brief else ""))

    def approval_requested(self, agent: str, aid: int, summary: str) -> None:
        self.feed_item("approval", agent, "Meminta persetujuan atasan", f"Meminta persetujuan #{aid}: {snip(summary, 100)}")

    def handoff(self, src: str, dst: str, task: str, verb: str = "Meminta bantuan") -> None:
        dst_title = self.meta.get(dst, {}).get("title", dst).split(" — ")[0]
        self.set_status(src, "delegating", f"{verb} {dst_title}", f"{verb} {dst_title}: {snip(task, 70)}", to=dst)
        self.feed_item("handoff", src, f"{verb} {dst_title}",
                       f"{verb} {dst_title}: {snip(task, 100)}", to=dst)

    def meeting_update(self, active: bool, kind: str = "", lines_public: list | None = None, lines_private: list | None = None,
                       until: float = 0) -> None:
        """Rapat subuh/malam: semua agen berjalan ke ruang rapat di kantor 3D."""
        with self.lock:
            self.meeting = {"active": active, "kind": kind, "until": until, "lines_public": lines_public or [],
                            "lines_private": lines_private or [], "started": time.time()}
        self._push({"type": "meeting", **self.meeting})

    def end(self, agent: str, session: str, final: str, error: bool = False) -> None:
        with self.lock:
            self.busy[agent] = max(0, self.busy[agent] - 1)
            still = self.busy[agent] > 0
        if error:
            self.feed_item("error", agent, "Terkendala (model tidak terjangkau)", snip(final, 120))
        else:
            self.feed_item("reply", agent, "Menyelesaikan tugas", f"Selesai: {snip(final, 110)}")
        if still:
            return
        if error:
            self.set_status(agent, "error", "Terkendala, menunggu pemulihan")
        elif self.pending_fn(agent):
            self.set_status(agent, "waiting_approval", "Menunggu persetujuan atasan")
        elif session.startswith("telegram:"):
            self.set_status(agent, "chatting", "Membalas di Telegram")
            t = threading.Timer(5.0, self.settle, (agent,))
            t.daemon = True
            t.start()
        else:
            self.settle(agent)

    def settle(self, agent: str) -> None:
        """Kembali ke status tenang jika tidak ada pekerjaan lain."""
        with self.lock:
            if self.busy[agent] > 0:
                return
        if self.pending_fn(agent):
            self.set_status(agent, "waiting_approval", "Menunggu persetujuan atasan")
        else:
            self.set_status(agent, "idle", "Siap bekerja")

    # ---------- langganan & tampilan ----------
    def subscribe(self) -> queue.Queue:
        q: queue.Queue = queue.Queue()
        with self.lock:
            self.subs.add(q)
        return q

    def unsubscribe(self, q: queue.Queue) -> None:
        with self.lock:
            self.subs.discard(q)

    @staticmethod
    def view(ev: dict, owner: bool) -> dict:
        """Salin event untuk klien. Field privat dibuang untuk mode lihat-saja."""
        out = {k: ev[k] for k in ("type", "id", "ts", "agent", "status", "kind", "to", "since", "case_id", "case_status", "act", "spot", "duration") if k in ev}
        if ev.get("type") == "meeting":
            out.update(active=ev.get("active"), until=ev.get("until"), started=ev.get("started"),
                       lines=ev.get("lines_private") if owner else ev.get("lines_public"))
            out["kind"] = ev.get("kind")
            return out
        if ev.get("type") == "case":
            if owner:
                out["title"] = ev.get("title", "")
            return out
        if "public" in ev:
            out["public"] = ev["public"]
        if owner and "private" in ev:
            out["private"] = ev["private"]
        out["text"] = (ev.get("private") if owner else ev.get("public")) or ev.get("public", "")
        return out

    def snapshot(self, owner: bool) -> dict:
        with self.lock:
            agents = []
            for name, meta in self.meta.items():
                st = self.state[name]
                agents.append({"name": name, "title": meta["title"], "color": meta["color"],
                               "division": meta.get("division", ""), "role": meta.get("role", "sub"), "alias": meta.get("alias", name),
                               "status": st["status"], "since": st["since"], "to": st["to"], "act": st.get("act", "idle"),
                               "text": st["private"] if owner else st["public"]})
            feed = [self.view(f, owner) for f in self.feed]
            meeting = self.view({"type": "meeting", **self.meeting}, owner)
        cases = [{"case_id": c["id"], "case_status": c["status"], **({"title": c["title"]} if owner else {})} for c in self.cases_fn()]
        return {"type": "snapshot", "agents": agents, "feed": feed, "cases": cases, "meeting": meeting, "now": time.time(), "owner": owner}
