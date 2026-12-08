"""Rapat subuh & malam.

1. Semua agen "berjalan" ke ruang rapat di kantor 3D.
2. Tiap agen lapor 3 baris: ✅ kelar · ⏳ lagi jalan · ❓ butuh keputusan owner.
   Mode `data` (bawaan): disusun dari log/tugas/persetujuan agen itu sendiri — 0 token, tidak bisa mengarang.
   Mode `llm`: agen yang punya aktivitas merangkai 3 barisnya sendiri dari data yang sama (berbiaya token).
3. Manajer merangkum. Pagi: jadwal + prioritas + deadline. Malam: rekap + usulan prioritas besok.
4. Dikirim ke Telegram owner, disimpan ke vault/Rapat (Obsidian) dan tabel meetings.
"""
from __future__ import annotations

import json
import threading
import time
from datetime import datetime, timedelta

from .llm import LLMError
from .tasks import Tasks

KIND_LABEL = {"pagi": "Rapat subuh", "malam": "Rapat malam"}


def _since_last(rt, kind: str) -> float:
    r = rt.db.q("SELECT ts FROM meetings ORDER BY id DESC LIMIT 1")
    return r[0]["ts"] if r else time.time() - 86400


def agent_report(rt, name: str, since: float) -> dict:
    """Data mentah + 3 baris (mode data) untuk satu agen."""
    done_tasks = rt.db.q("SELECT * FROM tasks WHERE owner=? AND status='selesai' AND done_ts>=?", (name, since))
    arts = rt.db.q("SELECT type, version, status FROM artifacts WHERE producer=? AND created>=?", (name, since))
    finished = rt.db.q("SELECT private FROM activity WHERE agent=? AND kind='reply' AND ts>=? ORDER BY id DESC LIMIT 3", (name, since))
    errors = rt.db.q("SELECT COUNT(*) n FROM activity WHERE agent=? AND kind='error' AND ts>=?", (name, since))[0]["n"]
    running = rt.tasks.list(owner=name, status="jalan")
    st = rt.bus.state.get(name, {})
    pend = rt.approvals.pending(name)
    waiting = rt.tasks.list(owner=name, status="nunggu_owner")
    esc = rt.db.q("SELECT type, version FROM artifacts WHERE producer=? AND status='escalated'", (name,))
    inc = rt.db.q("SELECT kind, detail FROM incidents WHERE agent=? AND resolved IS NULL", (name,))

    kelar = [f"tugas #{t['id']} {t['title'][:60]}" for t in done_tasks[:3]]
    kelar += [f"artefak {a['type']} v{a['version']} ({a['status']})" for a in arts[:3]]
    if not kelar and finished:
        kelar = [" ".join(f["private"].replace("Selesai:", "").split())[:90] for f in finished[:2]]
    jalan = [f"#{t['id']} {t['title'][:60]}" + (f" (tenggat {t['due']})" if t["due"] else "") for t in running[:3]]
    if st.get("status") in ("thinking", "tool", "delegating"):
        jalan.insert(0, st.get("private", "")[:80])
    butuh = [f"persetujuan #{p['id']}: {p['summary'][:70]}" for p in pend[:3]]
    butuh += [f"#{t['id']} {t['title'][:60]}" for t in waiting[:3]]
    butuh += [f"artefak {a['type']} v{a['version']} dieskalasi" for a in esc[:2]]
    butuh += [f"{i['kind']}: {i['detail'][:60]}" for i in inc[:2]]
    if errors:
        jalan.append(f"{errors} kendala sejak rapat lalu")
    active = bool(kelar or jalan or butuh)
    lines = ["✅ " + ("; ".join(kelar) or "-"), "⏳ " + ("; ".join(jalan) or "-"), "❓ " + ("; ".join(butuh) or "-")]
    public = [f"✅ {len(kelar)} kelar", f"⏳ {len(jalan)} jalan", f"❓ {len(butuh)} butuh keputusan"]
    return {"agent": name, "alias": rt.alias(name), "active": active, "lines": lines, "public": public,
            "raw": {"kelar": kelar, "jalan": jalan, "butuh": butuh}}


def _llm_lines(rt, rep: dict) -> list[str]:
    ag = rt.agents[rep["agent"]]
    msgs = [{"role": "system", "content": f"Anda {ag.cfg.alias}. Lapor rapat tim dalam TEPAT 3 baris berawalan ✅, ⏳, ❓. "
                                          "Hanya dari data berikut; jangan menambah fakta. Maks 120 karakter per baris."},
            {"role": "user", "content": json.dumps(rep["raw"], ensure_ascii=False)}]
    try:
        out = rt.llm_chat(rep["agent"], msgs, model=ag.cfg.model).get("content", "")
    except LLMError:
        return rep["lines"]
    lines = [ln.strip() for ln in out.splitlines() if ln.strip()][:3]
    return lines if len(lines) == 3 else rep["lines"]


def build_data(rt, kind: str) -> dict:
    since = _since_last(rt, kind)
    reports = [agent_report(rt, n, since) for n in rt.agents]
    if rt.settings.rapat_laporan == "llm":
        for r in reports:
            if r["active"]:
                r["lines"] = _llm_lines(rt, r)
    today = rt.tasks.today()
    board = rt.tasks.board()
    due_today = [t for t in rt.tasks.list() if t["due"] == today.isoformat()]
    tomorrow = (today + timedelta(days=1)).isoformat()
    return {"kind": kind, "date": today.isoformat(), "reports": reports,
            "deadline": [Tasks.fmt(t) for t in board["deadline"][:10]],
            "due_today": [Tasks.fmt(t) for t in due_today[:10]],
            "due_tomorrow": [Tasks.fmt(t) for t in rt.tasks.list() if t["due"] == tomorrow][:10],
            "nunggu_owner": [Tasks.fmt(t) for t in board["nunggu_owner"][:10]],
            "jalan": [Tasks.fmt(t) for t in board["jalan"][:12]],
            "pending_approvals": [f"#{p['id']} {rt.alias(p['agent'])}: {p['summary'][:100]}" for p in rt.approvals.pending()[:10]],
            "cases": [f"{c['id']} {c['status']} — {c['title'][:60]}" for c in rt.wf.list_cases()[:8] if c["status"] not in ("CLOSED", "CANCELLED")],
            "health": rt.team_health_text()}


PROMPT = {
    "pagi": ("Susun RINGKASAN RAPAT SUBUH untuk owner (Bahasa Indonesia, ringkas, siap dibaca di HP). Bagian:\n"
             "1) Jadwal hari ini (tugas jatuh tempo hari ini, case aktif)\n2) Prioritas hari ini (maks 5, urut)\n"
             "3) Deadline 7 hari\n4) Butuh keputusan owner (persetujuan, tugas nunggu owner, eskalasi)\n"
             "Hanya dari DATA; jangan mengarang. Bila kosong, tulis '-'. Maks 1200 karakter."),
    "malam": ("Susun RINGKASAN RAPAT MALAM untuk owner (Bahasa Indonesia, ringkas, siap dibaca di HP). Bagian:\n"
              "1) Rekap hari ini (yang kelar per agen, singkat)\n2) Kendala/macet\n3) Usulan prioritas besok (maks 5, beri alasan singkat)\n"
              "4) Butuh keputusan owner\nHanya dari DATA; jangan mengarang. Bila kosong, tulis '-'. Maks 1200 karakter."),
}


def fallback_summary(data: dict) -> str:
    def sec(title, items):
        return f"*{title}*\n" + ("\n".join(f"• {x}" for x in items) if items else "• -")
    active = [r for r in data["reports"] if r["active"]]
    if data["kind"] == "pagi":
        parts = [sec("Jadwal hari ini", data["due_today"] + data["cases"]), sec("Sedang jalan", data["jalan"]),
                 sec("Deadline 7 hari", data["deadline"]), sec("Butuh keputusan owner", data["pending_approvals"] + data["nunggu_owner"])]
    else:
        parts = [sec("Rekap hari ini", [f"{r['alias']}: {r['lines'][0][2:]}" for r in active if r["lines"][0] != "✅ -"]),
                 sec("Besok jatuh tempo", data["due_tomorrow"]), sec("Usulan prioritas besok", data["deadline"][:5]),
                 sec("Butuh keputusan owner", data["pending_approvals"] + data["nunggu_owner"])]
    return "\n\n".join(parts)


def summarize(rt, data: dict) -> str:
    mgr = rt.orchestrator
    slim = {k: v for k, v in data.items() if k != "reports"}
    slim["laporan_agen"] = {r["alias"]: r["lines"] for r in data["reports"] if r["active"]}
    slim["agen_siaga"] = [r["alias"] for r in data["reports"] if not r["active"]]
    msgs = [{"role": "system", "content": "Anda N.A.T.A., manajer tim karyawan AI. " + PROMPT[data["kind"]]},
            {"role": "user", "content": "DATA:\n" + json.dumps(slim, ensure_ascii=False)[:14000]}]
    try:
        out = rt.llm_chat(mgr, msgs, model=rt.agents[mgr].cfg.model).get("content", "").strip()
        if out:
            return out
    except (LLMError, KeyError):
        pass
    return fallback_summary(data)


def run_meeting(rt, kind: str, send: bool = True) -> dict:
    if kind not in KIND_LABEL:
        raise ValueError("kind: pagi | malam")
    now = datetime.now(rt.tz)
    until = time.time() + rt.settings.rapat_tampil_detik
    rt.bus.meeting_update(True, kind, [KIND_LABEL[kind]], [KIND_LABEL[kind] + " sedang berlangsung…"], until)
    rt.bus.feed_item("meeting", rt.orchestrator, f"{KIND_LABEL[kind]} dimulai", f"{KIND_LABEL[kind]} dimulai: semua agen lapor 3 baris")
    data = build_data(rt, kind)
    summary = summarize(rt, data)
    active = [r for r in data["reports"] if r["active"]]
    idle = [r["alias"] for r in data["reports"] if not r["active"]]
    head = f"📋 {KIND_LABEL[kind]} · {now:%a %d %b %H.%M}"
    tail = "\n\n↩️ Balas pesan ini untuk memberi arahan ke N.A.T.A. (mis. \"besok prioritaskan A\")."
    msg = f"{head}\n\n{summary}"
    if active:
        msg += "\n\n— Laporan agen —\n" + "\n".join(f"{r['alias']}\n  " + "\n  ".join(r["lines"]) for r in active[:12])
        if len(active) > 12:
            msg += f"\n(+{len(active) - 12} agen lain di catatan rapat)"
    if idle:
        msg += f"\n\nSiaga: {', '.join(idle)}"
    msg += tail
    # notulen ke vault (Obsidian)
    body = (f"## Ringkasan Manajer\n{summary}\n\n## Laporan agen\n" +
            "\n".join(f"### {r['alias']}\n" + "\n".join(f"- {ln}" for ln in r["lines"]) for r in active) +
            (f"\n\n## Siaga\n{', '.join(idle)}" if idle else "") +
            "\n\n## Data\n" + "\n".join(f"- {x}" for x in data["deadline"]) )
    note = rt.vault.write_note("rapat", f"{now:%Y-%m-%d} {kind}", body,
                               {"jenis": kind, "tanggal": f"{now:%Y-%m-%d}", "tags": ["rapat", kind]}, author="N.A.T.A.", mode="baru")
    rt.db.x("INSERT INTO meetings(ts, kind, summary, reports, note_path) VALUES (?,?,?,?,?)",
            (time.time(), kind, summary, json.dumps([{k: r[k] for k in ("agent", "alias", "lines", "active")} for r in data["reports"]], ensure_ascii=False), note))
    rt.vault.log("N.A.T.A.", f"{KIND_LABEL[kind]} selesai → [[{note[:-3]}]]")
    lines_priv = [ln for ln in summary.splitlines() if ln.strip()][:8]
    rt.bus.meeting_update(True, kind, [KIND_LABEL[kind], f"{len(active)} agen lapor"], lines_priv, until)
    rt.bus.feed_item("meeting", rt.orchestrator, f"{KIND_LABEL[kind]} selesai, ringkasan dikirim", f"{KIND_LABEL[kind]} selesai: {summary[:120]}")
    t = threading.Timer(max(1.0, until - time.time()), lambda: rt.bus.meeting_update(False, kind))
    t.daemon = True
    t.start()
    if send:
        rt.notify_owner(rt.orchestrator, msg)
    return {"summary": summary, "message": msg, "note": note, "reports": data["reports"]}
