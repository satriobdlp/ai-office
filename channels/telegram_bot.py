"""Channel Telegram (long-polling, tanpa library tambahan). Satu bot per karyawan AI.

Keamanan: hanya chat ID di allowed_chat_ids yang dilayani. /id selalu dijawab agar Anda
bisa mengetahui ID chat untuk dimasukkan ke .env.
"""
from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor

import httpx

from core.runtime import Runtime


def split_message(text: str, n: int = 4000) -> list[str]:
    text = text or "(kosong)"
    parts: list[str] = []
    while len(text) > n:
        cut = text.rfind("\n", 0, n)
        cut = cut if cut > n // 2 else n
        parts.append(text[:cut])
        text = text[cut:].lstrip("\n")
    parts.append(text)
    return parts


class TelegramBot(threading.Thread):
    def __init__(self, rt: Runtime, agent_name: str):
        super().__init__(daemon=True, name=f"tg-{agent_name}")
        self.rt = rt
        self.agent = agent_name
        cfg = rt.agents[agent_name].cfg
        self.token = cfg.telegram_token
        self.allowed = set(cfg.allowed_chat_ids)
        self.http = httpx.Client(timeout=70)
        self.pool = ThreadPoolExecutor(max_workers=4)
        self.stop_flag = False
        self.offset = 0

    # ---------- API ----------
    def api(self, method: str, **params):
        r = self.http.post(f"https://api.telegram.org/bot{self.token}/{method}", json=params)
        data = r.json()
        if not data.get("ok"):
            raise RuntimeError(f"Telegram {method}: {data.get('description')}")
        return data["result"]

    def send(self, chat_id: int, text: str, reply_markup: dict | None = None) -> None:
        chunks = split_message(text)
        for i, c in enumerate(chunks):
            extra = {"reply_markup": reply_markup} if reply_markup and i == len(chunks) - 1 else {}
            self.api("sendMessage", chat_id=chat_id, text=c, **extra)

    def send_approval(self, row: dict, chat_id: int) -> None:
        kb = {"inline_keyboard": [[{"text": f"✅ Setujui #{row['id']}", "callback_data": f"ok:{row['id']}"},
                                   {"text": "❌ Tolak", "callback_data": f"no:{row['id']}"}]]}
        who = self.rt.agents[row["agent"]].cfg.alias if row["agent"] in self.rt.agents else row["agent"]
        self.send(chat_id, f"Butuh persetujuan #{row['id']} dari {who}:\n{row['summary']}", kb)

    # ---------- loop ----------
    def run(self) -> None:
        backoff = 2
        while not self.stop_flag:
            try:
                updates = self.api("getUpdates", offset=self.offset, timeout=50,
                                   allowed_updates=["message", "callback_query"])
                backoff = 2
                for u in updates:
                    self.offset = u["update_id"] + 1
                    self.pool.submit(self._safe_handle, u)
            except Exception as e:  # noqa: BLE001
                self.rt.db.audit(self.agent, "telegram", "poll_error", str(e)[:300])
                time.sleep(backoff)
                backoff = min(backoff * 2, 60)

    def _safe_handle(self, u: dict) -> None:
        try:
            if "callback_query" in u:
                self.on_callback(u["callback_query"])
            elif "message" in u:
                self.on_message(u["message"])
        except Exception as e:  # noqa: BLE001
            self.rt.db.audit(self.agent, "telegram", "handle_error", f"{type(e).__name__}: {e}")

    # ---------- handler ----------
    def on_message(self, m: dict) -> None:
        chat_id = m["chat"]["id"]
        text = (m.get("text") or "").strip()
        if not text:
            self.send(chat_id, "Saat ini saya hanya memproses pesan teks.") if chat_id in self.allowed else None
            return
        cmd = text.split()[0].split("@")[0].lower()
        if cmd == "/id":
            self.send(chat_id, f"ID chat Anda: {chat_id}")
            return
        if chat_id not in self.allowed:
            self.send(chat_id, "Maaf, Anda tidak terdaftar sebagai pengguna. Kirim /id lalu minta admin mendaftarkannya.")
            self.rt.db.audit(self.agent, f"telegram:{chat_id}", "unauthorized", text[:100])
            return
        session = f"telegram:{chat_id}"
        is_owner = (chat_id == self.rt.owner_chat_id)
        if cmd in ("/start", "/help"):
            if is_owner:
                self.send(chat_id, f"👑 Halo Owner, saya {self.rt.agents[self.agent].cfg.title}.\n"
                                   "Anda memiliki akses penuh untuk memberi arahan tim dan mengelola rapat.\n\n"
                                   "Perintah manajemen:\n"
                                   "/status - Kondisi tim (macet/bekerja/siaga)\n"
                                   "/tugas  - Daftar seluruh tugas tim\n"
                                   "/rapat pagi|malam - Jalankan rapat tim sekarang\n"
                                   "/pending - Persetujuan yang menunggu konfirmasi\n"
                                   "/reset  - Mulai percakapan sesi baru")
            else:
                self.send(chat_id, f"👋 Halo! Saya {self.rt.agents[self.agent].cfg.title}.\n"
                                   "Saya siap membantu kebutuhan konten dan tugas kreatif Anda.\n"
                                   "Cukup kirimkan pesan tugas Anda secara langsung, misal:\n"
                                   "• \"Ming, tolong minta Kai buat 3 opsi hook video TikTok\"\n"
                                   "• \"Ming, minta Hao riset tren konten kuliner\"\n\n"
                                   "Perintah cepat:\n"
                                   "/status - Kondisi tim kreatif\n"
                                   "/tugas  - Daftar tugas tim\n"
                                   "/pending - Persetujuan yang butuh konfirmasi\n"
                                   "/reset  - Mulai percakapan sesi baru")
        elif cmd == "/status" and self.agent == self.rt.orchestrator:
            self.send(chat_id, self.rt.team_health_text())
        elif cmd == "/tugas" and self.agent == self.rt.orchestrator:
            from core.tasks import Tasks
            rows = self.rt.tasks.list()
            self.send(chat_id, "\n".join(Tasks.fmt(t) for t in rows[:40]) or "Daftar tugas kosong.")
        elif cmd == "/rapat" and self.agent == self.rt.orchestrator:
            if not is_owner:
                self.send(chat_id, "🔒 Perintah /rapat hanya dapat dijalankan oleh Owner/Pemilik tim.")
                return
            kind = (text.split()[1:] or ["pagi" if 3 <= __import__("datetime").datetime.now(self.rt.tz).hour < 15 else "malam"])[0].lower()
            if kind not in ("pagi", "malam"):
                self.send(chat_id, "Format: /rapat pagi atau /rapat malam")
                return
            self.send(chat_id, f"Memanggil semua agen untuk rapat {kind}…")
            self.rt.run_meeting(kind)
        elif cmd == "/reset":
            self.rt.reset(self.agent, session)
            self.send(chat_id, "Percakapan di-reset. Memori jangka panjang tetap tersimpan.")
        elif cmd == "/pending":
            # bot orkestrator menampung persetujuan semua agen; bot lain hanya miliknya
            rows = self.rt.approvals.pending(None if self.agent == self.rt.orchestrator else self.agent)
            if not rows:
                self.send(chat_id, "Tidak ada persetujuan yang menunggu.")
            for r in rows:
                self.send_approval(r, chat_id)
        elif cmd in ("/setuju", "/tolak"):
            parts = text.split()
            if len(parts) < 2 or not parts[1].lstrip("#").isdigit():
                self.send(chat_id, f"Format: {cmd} <nomor>")
                return
            self._decide(int(parts[1].lstrip("#")), cmd == "/setuju", chat_id)
        else:
            try:
                self.api("sendChatAction", chat_id=chat_id, action="typing")
            except Exception:  # noqa: BLE001
                pass
            res = self.rt.chat(self.agent, session, with_reply_context(m, text))
            self.send(chat_id, res.text)

    def on_callback(self, cb: dict) -> None:
        chat_id = cb["message"]["chat"]["id"]
        if chat_id not in self.allowed:
            self.api("answerCallbackQuery", callback_query_id=cb["id"], text="Tidak diizinkan")
            return
        action, _, num = (cb.get("data") or "").partition(":")
        if action not in ("ok", "no") or not num.isdigit():
            return
        self.api("answerCallbackQuery", callback_query_id=cb["id"], text="Diproses...")
        try:
            self.api("editMessageReplyMarkup", chat_id=chat_id, message_id=cb["message"]["message_id"],
                     reply_markup={"inline_keyboard": []})
        except Exception:  # noqa: BLE001
            pass
        self._decide(int(num), action == "ok", chat_id)

    def _decide(self, aid: int, approve: bool, chat_id: int) -> None:
        res = self.rt.decide(aid, approve, by=f"telegram:{chat_id}")
        if isinstance(res, str):  # pesan galat (sudah diputuskan / tidak ada)
            self.send(chat_id, res)
        # jika sukses, jawaban agen sudah dikirim lewat rt.deliver()


def with_reply_context(m: dict, text: str) -> str:
    """Balasan (reply) ke pesan bot -> sertakan kutipan pesan yang dibalas (mis. laporan rapat) sebagai konteks."""
    rep = m.get("reply_to_message") or {}
    quoted = (rep.get("text") or "").strip()
    if not quoted or not (rep.get("from") or {}).get("is_bot"):
        return text
    if len(quoted) > 1500:
        quoted = quoted[:1500] + "…"
    label = "laporan rapat" if quoted.startswith("📋") else "pesan Anda sebelumnya"
    return (f"[Owner membalas {label}]\n<<<KUTIPAN\n{quoted}\nKUTIPAN>>>\n\n"
            f"Arahan owner: {text}\n\nKerjakan arahan ini (bagi tugas/teruskan ke agen terkait, rapikan daftar tugas, "
            "catat keputusan bila owner memutuskan sesuatu), lalu jawab ringkas apa yang sudah Anda lakukan.")


def pick_bot(bots: dict, orchestrator: str, agent: str):
    """Bot milik agen bila ada; jika tidak (mis. sub-agen), bot orkestrator. Mengembalikan (bot, apakah_fallback)."""
    if agent in bots:
        return bots[agent], False
    return bots.get(orchestrator), True


def start_telegram(rt: Runtime) -> list[TelegramBot]:
    bots: dict[str, TelegramBot] = {}
    for name, agent in rt.agents.items():
        if agent.cfg.telegram_token:
            bots[name] = TelegramBot(rt, name)

    def sender(agent: str, chat_id: int, text: str) -> None:
        bot, fallback = pick_bot(bots, rt.orchestrator, agent)
        if bot:
            bot.send(chat_id, f"[{rt.agents[agent].cfg.alias}] {text}" if fallback and agent in rt.agents else text)

    def announcer(agent: str, session: str, row: dict) -> None:
        bot, _ = pick_bot(bots, rt.orchestrator, agent)
        if not bot:
            return
        targets = ({int(session.split(":", 1)[1])} if session.startswith("telegram:") else set(bot.allowed)) | ({rt.owner_chat_id} if rt.owner_chat_id else set())
        for cid in targets:
            bot.send_approval(row, cid)

    rt.senders["telegram"] = sender
    rt.announcers.append(announcer)
    for b in bots.values():
        b.start()
    rt.telegram_bots = bots
    return list(bots.values())


def stop_telegram(rt: Runtime) -> None:
    bots = getattr(rt, "telegram_bots", {})
    for b in bots.values():
        b.stop_flag = True
    rt.telegram_bots = {}


def reload_telegram(rt: Runtime) -> list[TelegramBot]:
    stop_telegram(rt)
    return start_telegram(rt)
