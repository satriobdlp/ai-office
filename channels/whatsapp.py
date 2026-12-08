"""WhatsApp Baileys Bridge Channel & RAG Knowledge Integration for AI Office."""
from __future__ import annotations

import os
import re
import subprocess
import threading
import time
from pathlib import Path
from typing import TYPE_CHECKING, Any

import httpx

if TYPE_CHECKING:
    from core.runtime import Runtime

BRIDGE_DIR = Path(__file__).resolve().parent.parent / "bridge-wa"
_bridge_proc: subprocess.Popen | None = None


def get_bridge_url(rt: Runtime) -> str:
    port = getattr(rt.settings, "wa_bridge_port", 3002)
    return f"http://127.0.0.1:{port}"


def get_bridge_status(rt: Runtime) -> dict[str, Any]:
    url = f"{get_bridge_url(rt)}/api/wa/status"
    try:
        with httpx.Client(timeout=2.5) as client:
            resp = client.get(url)
            if resp.status_code == 200:
                return resp.json()
    except Exception:
        pass
    return {"status": "disconnected", "qr": None, "user": None}


def start_bridge_daemon(rt: Runtime) -> dict[str, Any]:
    global _bridge_proc
    status = get_bridge_status(rt)
    if status.get("status") in ("connected", "qr_ready", "connecting"):
        return {"ok": True, "message": "WhatsApp Bridge sudah berjalan", "status": status["status"]}
    if status.get("status") == "logged_out":
        res = reconnect_bridge(rt)
        return {"ok": bool(res.get("success", res.get("ok", True))), "message": "Meminta QR baru dari WhatsApp Bridge", "status": "connecting"}

    # Cek apakah server HTTP bridge sebenarnya sudah hidup meski status 'disconnected'
    try:
        with httpx.Client(timeout=1.5) as client:
            if client.get(f"{get_bridge_url(rt)}/health").status_code == 200:
                reconnect_bridge(rt)
                return {"ok": True, "message": "WhatsApp Bridge aktif; memulai koneksi ulang", "status": "connecting"}
    except Exception:
        pass

    port = str(getattr(rt.settings, "wa_bridge_port", 3002))
    dash_host = getattr(rt.settings, "dashboard_host", "127.0.0.1")
    if dash_host in ("0.0.0.0", ""):
        dash_host = "127.0.0.1"
    dash_port = getattr(rt.settings, "dashboard_port", 8899)
    webhook_url = f"http://{dash_host}:{dash_port}/api/whatsapp/incoming"

    env = os.environ.copy()
    env["WA_BRIDGE_PORT"] = port
    env["AI_OFFICE_WEBHOOK"] = webhook_url

    node_exe = "node"
    server_js = str(BRIDGE_DIR / "server.js")

    creation_flags = 0
    if os.name == "nt":
        creation_flags = subprocess.CREATE_NEW_PROCESS_GROUP | getattr(subprocess, "DETACHED_PROCESS", 0x00000008)

    try:
        _bridge_proc = subprocess.Popen(
            [node_exe, server_js],
            cwd=str(BRIDGE_DIR),
            env=env,
            creationflags=creation_flags,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return {"ok": True, "message": "WhatsApp Bridge daemon berhasil dinyalakan", "port": port}
    except Exception as e:
        return {"ok": False, "error": f"Gagal menyalakan WhatsApp Bridge: {e}"}


def reconnect_bridge(rt: Runtime) -> dict[str, Any]:
    url = f"{get_bridge_url(rt)}/api/wa/reconnect"
    try:
        with httpx.Client(timeout=5.0) as client:
            resp = client.post(url)
            return resp.json()
    except Exception as e:
        return {"ok": False, "error": str(e)}


def logout_bridge(rt: Runtime) -> dict[str, Any]:
    url = f"{get_bridge_url(rt)}/api/wa/logout"
    try:
        with httpx.Client(timeout=5.0) as client:
            resp = client.post(url)
            return resp.json()
    except Exception as e:
        return {"ok": False, "error": str(e)}


def stop_bridge(rt: Runtime) -> dict[str, Any]:
    url = f"{get_bridge_url(rt)}/api/wa/stop"
    try:
        with httpx.Client(timeout=5.0) as client:
            resp = client.post(url)
            return resp.json()
    except Exception as e:
        return {"ok": False, "error": str(e)}


def send_wa_message(rt: Runtime, jid: str, text: str) -> bool:
    url = f"{get_bridge_url(rt)}/api/wa/send"
    try:
        with httpx.Client(timeout=10.0) as client:
            resp = client.post(url, json={"jid": jid, "text": text})
            return resp.status_code == 200 and resp.json().get("success", False)
    except Exception:
        return False


def send_wa_presence(rt: Runtime, jid: str, state: str) -> bool:
    url = f"{get_bridge_url(rt)}/api/wa/presence"
    try:
        with httpx.Client(timeout=4.0) as client:
            resp = client.post(url, json={"jid": jid, "state": state})
            return resp.status_code == 200
    except Exception:
        return False


def get_rag_markdown_context(rt: Runtime, user_query: str) -> tuple[str, list[str]]:
    """Mengumpulkan konteks dari file markdown yang ada di vault (Klien, Konteks, SOP, dsb)."""
    used_docs: list[str] = []
    blocks: list[str] = []

    # 1. Selalu sertakan semua dokumen pedoman utama di vault/Konteks/
    konteks_dir = rt.vault.root / "Konteks"
    if konteks_dir.exists():
        for kf in sorted(konteks_dir.glob("*.md")):
            rel_name = f"Konteks/{kf.name}"
            if rel_name not in used_docs:
                try:
                    content = kf.read_text(encoding="utf-8", errors="replace")[:4500]
                    used_docs.append(rel_name)
                    blocks.append(f"### [Dokumen Pedoman: {kf.name}]\n{content.strip()}")
                except Exception:
                    pass

    # 2. Dokumen spesifik tambahan relevan melalui FTS / Search (misal dari Klien atau SOP)
    try:
        search_hits = rt.vault.search(user_query, k=4)
        for h in search_hits:
            p_str = h.get("path", "")
            if p_str and p_str not in used_docs:
                try:
                    content = rt.vault.read(p_str, limit=2500)
                    used_docs.append(p_str)
                    blocks.append(f"### [Dokumen Terkait: {p_str}]\n{content.strip()}")
                except Exception:
                    pass
    except Exception:
        pass

    context_str = "\n\n".join(blocks)
    return context_str, used_docs


def sanitize_wa_reply(text: str) -> str:
    """Membersihkan format output agar ramah WhatsApp (tanpa header markdown # dan tag XML)."""
    t = text or ""
    # Hapus tag XML seperti <thinking>...</thinking>
    t = re.sub(r"<thinking>[\s\S]*?</thinking>", "", t, flags=re.IGNORECASE)
    t = re.sub(r"<[^>]+>", "", t)
    # Ubah header markdown # Title -> *Title*
    lines = []
    for line in t.split("\n"):
        m = re.match(r"^\s*#{1,6}\s+(.*)$", line)
        if m:
            lines.append(f"*{m.group(1).strip()}*")
        else:
            lines.append(line)
    clean = "\n".join(lines).strip()
    return clean or "Halo! Terima kasih telah menghubungi kami. Ada yang bisa kami bantu?"


def clean_phone_number(remote_jid: str) -> str:
    phone = remote_jid.split("@")[0]
    if ":" in phone:
        phone = phone.split(":")[0]
    if not phone.startswith("+"):
        phone = f"+{phone}"
    return phone


def detect_job_position(text: str) -> str | None:
    """Mendeteksi apakah pelamar menyebutkan target posisi pekerjaan Luminous Cafe dalam pesannya."""
    if not text:
        return None
    t = text.lower().strip()

    # 1. Pilihan Berdasarkan Nomor Urut (1 - 7)
    # Contoh: "posisi nomor 3", "no 3", "pilih no. 4", "daftar nomor 1", "3", "no. 2"
    m_num = re.search(r"\b(?:posisi|nomor|no\.?|pilihan|urutan)?\s*([1-7])\b", t)
    if m_num and (any(kw in t for kw in ["no", "nomor", "posisi", "pilih", "daftar", "lamar", "minat", "apply", "ke-", "yg"]) or len(t) <= 6):
        num_map = {
            "1": "Manajer Operasional",
            "2": "HR",
            "3": "Cook / Kitchen Crew",
            "4": "Waiter / Waitress",
            "5": "Checker",
            "6": "Housekeeping",
            "7": "Steward"
        }
        num_val = m_num.group(1)
        if num_val in num_map:
            return num_map[num_val]

    # 2. Manajer Operasional
    if re.search(r"\b(manajer|manager|operational\s+manager|ops\s+manager|operasional)\b", t):
        return "Manajer Operasional"

    # 3. HR / HRD
    if re.search(r"\b(hr|hrd|human\s*resources?|personalia|rekruter)\b", t):
        return "HR"

    # 4. Cook / Kitchen Crew
    if re.search(r"\b(cook|kitchen|koki|chef|juru\s*masak|masak|dapur|kitchen\s*crew)\b", t):
        return "Cook / Kitchen Crew"

    # 5. Waiter / Waitress
    if re.search(r"\b(waiter|waitress|waiters|pelayan|pramusaji|server|service\s*crew|bagian\s*depan|service)\b", t):
        return "Waiter / Waitress"

    # 6. Checker
    if re.search(r"\b(checker|supervisi\s*order|pengawas\s*order|cek\s*order)\b", t):
        return "Checker"

    # 7. Housekeeping
    if re.search(r"\b(housekeeping|house\s*keeping|hk|kebersihan|cleaner|cleaning|cleaning\s*service|ob)\b", t):
        return "Housekeeping"

    # 8. Steward
    if re.search(r"\b(steward|cuci\s*piring|dishwasher|dish\s*washer|cuci\s*alat)\b", t):
        return "Steward"

    return None


def classify_message_intent(rt: Runtime, user_text: str, remote_jid: str, agent_name: str) -> tuple[bool, str]:
    """Menentukan apakah pesan terkait lowongan kerja / rekrutmen Luminous Cafe atau harus diabaikan (Opsi A).
    Mengembalikan (should_reply: bool, reason: str).
    """
    q_lower = user_text.lower().strip()

    # 1. Cek pola spam/scam instan (0 token) -> Abaikan langsung
    spam_patterns = [
        "pinjaman online", "pinjol", "dana gaib", "slot gacor", "dana instan", "bunga 0%",
        "promo pulsa", "paket data", "broadcast", "terusan:", "undian",
        "selamat nomor anda", "klaim hadiah", "transfer ke rek", "investasi modal",
        "judi online", "depo", "bonus new member", "link gacor", "pkv"
    ]
    if any(sp in q_lower for sp in spam_patterns):
        return False, "spam_promosi"

    # 2. Cek riwayat percakapan sebelumnya untuk nomor ini
    recent_chat = rt.db.q(
        "SELECT status, incoming_text FROM whatsapp_chats WHERE remote_jid=? AND status IN ('delivered', 'sent_attempt') ORDER BY id DESC LIMIT 1",
        (remote_jid,)
    )
    if recent_chat:
        # Kontak ini sudah pernah berada dalam alur percakapan rekrutmen aktif
        return True, "percakapan_rekrutmen_aktif"

    # 3. Cek kata kunci lowongan kerja / 7 posisi Luminous Cafe (0 token) -> Balas langsung
    loker_keywords = [
        "loker", "lowongan", "kerja", "lamar", "melamar", "karir", "career", "job", "vacancy",
        "recruit", "rekrut", "posisi", "cv", "resume", "berkas", "kitchen", "cook", "koki", "chef",
        "waiter", "waitress", "pelayan", "checker", "housekeeping", "hk", "steward", "cuci piring",
        "dishwasher", "hr", "hrd", "manajer", "manager", "operasional", "luminous", "cafe", "kafe",
        "gresik", "interview", "wawancara", "gaji", "shift", "ijazah", "masih ada", "masih buka",
        "buka loker", "info loker", "ada loker", "lowongan kerja", "part time", "full time",
        "syarat", "kriteria", "pengalaman"
    ]
    if any(k in q_lower for k in loker_keywords):
        return True, "kata_kunci_loker"

    # 4. Cek sapaan pembuka umum calon pelamar (0 token)
    greeting_patterns = [
        "halo", "hello", "hi", "hai", "selamat pagi", "selamat siang", "selamat sore", "selamat malam",
        "siang kak", "pagi kak", "sore kak", "malam kak", "permisi", "assalamualaikum", "assalamu'alaikum",
        "p", "tes", "mau tanya", "tanya kak", "halo kak", "siang min", "pagi min", "sore min", "halo min"
    ]
    if q_lower in greeting_patterns or any(q_lower == g for g in greeting_patterns):
        return True, "sapaan_awal_pelamar"

    # 5. Untuk pesan selain di atas, gunakan filter cerdas (1 kata) untuk memastikan
    try:
        messages = [
            {"role": "system", "content": (
                "Tugas Anda: Klasifikasikan pesan WhatsApp masuk ke nomor lowongan kerja Luminous Cafe di Gresik.\n"
                "Kategori:\n"
                "- REKRUTMEN : Jika pesan menanyakan pekerjaan, lowongan, karir, melamar kerja, atau pertanyaan calon pelamar.\n"
                "- ABAIKAN : Jika pesan adalah obrolan pribadi teman/keluarga (misal: ajakan nongkrong, urusan pribadi di luar kerja), salah sambung, atau penawaran produk/spam.\n\n"
                "Jawab HANYA 1 kata: 'REKRUTMEN' atau 'ABAIKAN'."
            )},
            {"role": "user", "content": f'Pesan: "{user_text}"'}
        ]
        res = rt.llm_chat(agent_name, messages, tools=None)
        ans = (res.get("content") or res.get("text") or "").strip().upper()
        if "REKRUTMEN" in ans:
            return True, "klasifikasi_rekrutmen"
        return False, "bukan_rekrutmen"
    except Exception:
        return False, "fallback_non_loker"


def process_incoming_whatsapp(rt: Runtime, payload: dict[str, Any]) -> dict[str, Any]:
    """Memproses pesan WhatsApp masuk, mengekstrak RAG markdown, menjalankan agen, dan membalas."""
    remote_jid = payload.get("remoteJid", "").strip()
    user_text = payload.get("text", "").strip()
    push_name = payload.get("pushName") or "Klien"

    if not remote_jid or not user_text:
        return {"ok": False, "error": "Pesan atau remoteJid kosong"}

    phone = clean_phone_number(remote_jid)
    agent_name = getattr(rt.settings, "wa_agent", "ming")
    if agent_name not in rt.agents:
        agent_name = rt.orchestrator or next(iter(rt.agents), "ming")

    session_id = f"wa:{remote_jid}"
    display_name = f"{push_name} ({phone})"

    # 0. Cek preferensi mode balasan (AI vs Manual Manusia) untuk nomor ini di CRM
    existing_contacts = rt.db.q("SELECT * FROM crm_contacts WHERE remote_jid=?", (remote_jid,))
    contact = existing_contacts[0] if existing_contacts else None
    contact_mode = contact.get("reply_mode", "ai") if contact else "ai"
    contact_status = contact.get("status", "inquiry") if contact else "inquiry"
    existing_pos = contact.get("applied_position", "") if contact else ""

    # Jika nomor ini diset ke mode MANUAL (balas manual oleh manusia):
    if contact_mode == "manual":
        rt.db.x(
            """INSERT INTO whatsapp_chats(ts, remote_jid, phone, name, incoming_text, reply_text, agent, status)
               VALUES (?,?,?,?,?,?,?,?)""",
            (time.time(), remote_jid, phone, push_name, user_text, "[Menunggu balasan manual manusia]", "human", "waiting_human")
        )
        rt.db.x(
            """INSERT INTO crm_contacts(remote_jid, phone, name, status, reply_mode, applied_position, notes, last_message, last_ts, created_at, updated_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?)
               ON CONFLICT(remote_jid) DO UPDATE SET
                 name=excluded.name,
                 phone=excluded.phone,
                 last_message=excluded.last_message,
                 last_ts=excluded.last_ts,
                 updated_at=excluded.updated_at
            """,
            (remote_jid, phone, push_name, contact_status, "manual", existing_pos, "", user_text, time.time(), time.time(), time.time())
        )
        rt.bus.feed_item("user", agent_name, f"WhatsApp Masuk (Mode Manual)", f"Chat dari {display_name}: \"{user_text[:60]}\" [Mode Manual Manusia - AI tidak membalas]")
        return {
            "ok": True,
            "action": "manual_human",
            "message": "Pesan diterima dalam antrean balasan manual manusia (AI dijeda untuk kontak ini)",
            "phone": phone,
            "sender": push_name
        }

    # 1. Smart Triage Filter (Opsi A): Filter pesan apakah terkait loker atau diabaikan
    should_reply, triage_reason = classify_message_intent(rt, user_text, remote_jid, agent_name)
    if not should_reply:
        # Catat chat non-loker ke database tanpa mengirim balasan WA (hemat token & jaga privasi)
        rt.db.x(
            """INSERT INTO whatsapp_chats(ts, remote_jid, phone, name, incoming_text, reply_text, agent, status)
               VALUES (?,?,?,?,?,?,?,?)""",
            (time.time(), remote_jid, phone, push_name, user_text, f"[DIABAIKAN: {triage_reason}]", agent_name, "ignored_unrelated")
        )
        rt.bus.feed_item("triage_ignore", agent_name, f"Chat Diabaikan (Non-Loker)", f"Chat dari {display_name} diabaikan: '{user_text[:60]}' ({triage_reason})")
        return {
            "ok": True,
            "action": "ignored",
            "reason": triage_reason,
            "phone": phone,
            "sender": push_name
        }

    # 2. Deteksi posisi yang dilamar (jika ada) dan perbarui CRM Kontak Pelamar
    new_detected_pos = detect_job_position(user_text)
    detected_pos = new_detected_pos or existing_pos

    # Cek apakah pelamar menyebutkan CV / berkas lampiran
    has_cv_mention = bool(re.search(r"\b(cv|resume|curriculum\s+vitae|berkas|dokumen|lampiran|file\s+pdf|\.pdf)\b", user_text.lower()))
    new_status = contact_status
    if has_cv_mention and new_status == "inquiry":
        new_status = "screening"

    rt.db.x(
        """INSERT INTO crm_contacts(remote_jid, phone, name, status, reply_mode, applied_position, notes, last_message, last_ts, created_at, updated_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?)
           ON CONFLICT(remote_jid) DO UPDATE SET
             name=excluded.name,
             phone=excluded.phone,
             applied_position=CASE WHEN excluded.applied_position != '' THEN excluded.applied_position ELSE crm_contacts.applied_position END,
             status=CASE WHEN excluded.status != 'inquiry' THEN excluded.status ELSE crm_contacts.status END,
             last_message=excluded.last_message,
             last_ts=excluded.last_ts,
             updated_at=excluded.updated_at
        """,
        (remote_jid, phone, push_name, new_status, contact_mode, detected_pos or "", "", user_text, time.time(), time.time(), time.time())
    )

    if new_detected_pos and new_detected_pos != existing_pos:
        rt.bus.feed_item("tool", agent_name, f"Posisi Pelamar Terdata: {new_detected_pos}", f"Kandidat {push_name} ({phone}) memilih posisi: {new_detected_pos}")

    # 3. Notifikasi aktivitas kantor & EventBus 3D untuk pesan yang valid
    rt.bus.feed_item("user", agent_name, f"WhatsApp dari {push_name}", f"WhatsApp dari {display_name}: \"{user_text[:70]}\"")

    # 2. Ambil konteks RAG dari dokumen Markdown
    rag_context, used_docs = get_rag_markdown_context(rt, user_text)

    # 3. Ambil riwayat percakapan sebelumnya untuk nomor ini
    history_rows = rt.db.q(
        "SELECT incoming_text, reply_text FROM whatsapp_chats WHERE remote_jid=? ORDER BY id DESC LIMIT 4",
        (remote_jid,)
    )
    chat_history = ""
    if history_rows:
        chat_history = "RIWAYAT PERCAKAPAN SEBELUMNYA:\n"
        for r in reversed(history_rows):
            chat_history += f"- Pengguna: \"{r['incoming_text']}\"\n"
            chat_history += f"- Anda: \"{r['reply_text']}\"\n"
        chat_history += "\n"

    # 4. Susun prompt berlandaskan Markdown Knowledge Base & Deteksi Posisi
    pos_guidance = ""
    if detected_pos:
        pos_guidance = f"""
INFORMASI TARGET POSISI PELAMAR:
- Pelamar ini SUDAH MEMILIH posisi: *{detected_pos}*.
- Sistem CRM telah otomatis mencatat pilihan posisi *{detected_pos}* ini ke database pelamar.
- TUGAS ANDA (Sesuai Skenario 2 SOP):
  1. JANGAN menanyakan lagi posisi apa yang ingin dilamar, dan JANGAN mengulang daftar 7 posisi lowongan!
  2. Konfirmasikan dengan hangat bahwa pilihan posisi *{detected_pos}* di Luminous Cafe telah dicatat dalam sistem kami.
  3. Mintakan pelamar melampirkan Curriculum Vitae (CV) terbaru mereka dalam format file PDF melalui chat ini agar berkasnya dapat segera ditinjau oleh tim rekrutmen.
"""

    instructions = f"""Anda sedang membalas pesan WhatsApp dari: {push_name} ({phone}).
Peran Anda: {rt.agents[agent_name].cfg.title} di AI Office / Brandstoria Studio.

PANDUAN MEMBALAS WHATSAPP:
1. Jawab pertanyaan pengguna SECARA AKURAT berdasarkan DOKUMEN PENGETAHUAN MARKDOWN (RAG) di bawah ini.
2. Gunakan Bahasa Indonesia yang santun, profesional, ramah, dan ringkas.
3. JANGAN mengarang data atau harga di luar dokumen pengetahuan. Jika informasi tidak ada di dokumen, katakan dengan sopan dan tawarkan untuk disambungkan ke tim Owner / Admin manusia.
4. FORMAT WHATSAPP: Jangan gunakan heading markdown (# atau ##) dan dilarang memakai tag XML. Gunakan format tebal (*teks*) atau miring (_teks_) jika perlu penekanan.

{chat_history}DOKUMEN PENGETAHUAN MARKDOWN (RAG):
{rag_context if rag_context else "(Tidak ada dokumen spesifik terdeteksi, gunakan profil umum AI Office)"}

{pos_guidance}
PESAN MASUK SAAT INI:
"{user_text}"
"""

    # 5. Jalankan Agen AI
    res = rt.chat(agent_name, session_id, instructions)
    raw_reply = res.text
    clean_reply = sanitize_wa_reply(raw_reply)

    # Post-check fallback: jika posisi belum terdeteksi dari pesan user, cek apakah balasan Lin menyebut konfirmasi posisi spesifik
    if not detected_pos:
        reply_pos = detect_job_position(clean_reply)
        if reply_pos:
            detected_pos = reply_pos
            rt.db.x(
                "UPDATE crm_contacts SET applied_position=?, updated_at=? WHERE remote_jid=?",
                (reply_pos, time.time(), remote_jid)
            )
            rt.bus.feed_item("tool", agent_name, f"Posisi Terkonfirmasi Lin: {reply_pos}", f"Lin mengonfirmasi posisi {reply_pos} untuk {push_name}")

    # 6. Jalankan simulasi mengetik & pengiriman di background agar responsif
    def _deliver_reply():
        try:
            # Typing presence 'composing'
            send_wa_presence(rt, remote_jid, "composing")
            # Human-like delay
            delay = min(max(len(clean_reply) * 0.03, 1.8), 6.5)
            time.sleep(delay)
            # Typing presence 'paused'
            send_wa_presence(rt, remote_jid, "paused")

            # Kirim pesan balasan via bridge
            sent = send_wa_message(rt, remote_jid, clean_reply)

            # Audit & Catat ke Database
            rt.db.x(
                """INSERT INTO whatsapp_chats(ts, remote_jid, phone, name, incoming_text, reply_text, agent, status)
                   VALUES (?,?,?,?,?,?,?,?)""",
                (time.time(), remote_jid, phone, push_name, user_text, clean_reply, agent_name, "delivered" if sent else "sent_attempt")
            )

            # Notifikasi ke EventBus 3D Office
            rt.bus.feed_item("reply", agent_name, f"Membalas WhatsApp {push_name}", f"Membalas ke {display_name}: \"{clean_reply[:70]}...\"")
        except Exception as err:
            rt.db.audit(agent_name, session_id, "wa_reply_error", str(err))

    threading.Thread(target=_deliver_reply, daemon=True, name=f"wa-reply-{remote_jid}").start()

    return {
        "ok": True,
        "agent": agent_name,
        "reply": clean_reply,
        "used_docs": used_docs,
        "phone": phone
    }
