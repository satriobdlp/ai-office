"""Dashboard web: login, obrolan dengan tiap karyawan AI, persetujuan, memori, audit log."""
from __future__ import annotations

import hashlib
import hmac
import html
import json
import os
import secrets
import time
from datetime import datetime
from urllib.parse import parse_qs, unquote

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, StreamingResponse

from core.config import ROOT
from core.runtime import Runtime
from pathlib import Path

from fastapi.responses import FileResponse, Response

from .office import MAX_STREAMS, sse_stream
from .office3d import BOARD_HTML, render as render_office, render_hq
from .nav import SIDEBAR_CSS, SIDEBAR_JS, render_sidebar
from .settings import render_credentials_page, render_password_page, render_quotas_page, render_telegram_page
from .knowledge import render_knowledge_page
from .whatsapp_view import render_whatsapp_page
from .crm_view import render_crm_page
from channels import whatsapp as wa_channel
from core import connections

STATIC = Path(__file__).resolve().parent / "static"

SESSION_TTL = 12 * 3600

CSS = """
:root{--bg:#f6f6f4;--fg:#1b1b1a;--mut:#6b6b66;--card:#fff;--bd:#e2e1dc;--ac:#1f4d3a;--ac2:#e8f0ec;--warn:#9a5b00;--bad:#a12c2c}
@media(prefers-color-scheme:dark){:root{--bg:#161615;--fg:#ecebe6;--mut:#9a998f;--card:#1f1f1d;--bd:#33332f;--ac:#7cc4a3;--ac2:#22302a;--warn:#e0a84a;--bad:#e07a7a}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.5 system-ui,sans-serif}
header{display:flex;gap:16px;align-items:center;padding:12px 20px;border-bottom:1px solid var(--bd);background:var(--card);flex-wrap:wrap}
header b{margin-right:auto}a{color:var(--ac);text-decoration:none}a:hover{text-decoration:underline}
main{max-width:980px;margin:0 auto;padding:20px 16px}h1{font-size:20px;margin:0 0 14px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:12px}
.card{background:var(--card);border:1px solid var(--bd);border-radius:10px;padding:14px}
.mut{color:var(--mut);font-size:13px}.badge{background:var(--ac2);color:var(--ac);padding:2px 8px;border-radius:99px;font-size:12px}
.warn{color:var(--warn)}button,input,textarea{font:inherit;color:inherit;background:var(--card);border:1px solid var(--bd);border-radius:8px;padding:8px 12px}
button{cursor:pointer;background:var(--ac);color:#fff;border-color:var(--ac)}button.sec{background:var(--card);color:var(--fg);border-color:var(--bd)}
button.bad{background:var(--bad);border-color:var(--bad)}textarea{width:100%;min-height:260px;font-family:ui-monospace,monospace;font-size:13px}
table{width:100%;border-collapse:collapse;font-size:13px}td,th{text-align:left;padding:6px 8px;border-bottom:1px solid var(--bd);vertical-align:top;word-break:break-word}
#log{display:flex;flex-direction:column;gap:10px;margin-bottom:12px;min-height:200px}
.m{padding:10px 12px;border-radius:10px;white-space:pre-wrap;max-width:85%}.u{align-self:flex-end;background:var(--ac2)}.a{align-self:flex-start;background:var(--card);border:1px solid var(--bd)}
form.row{display:flex;gap:8px}form.row input{flex:1}
"""


def page(title: str, body: str, nav: bool = True, path: str = "/", mode: str = "owner", token: str = "") -> HTMLResponse:
    if nav:
        sb = render_sidebar(current_path=path, mode=mode, token=token)
        content = f"<div class='mc-shell'>{sb}<div class='mc-main'><main>{body}</main></div></div>{SIDEBAR_JS}"
    else:
        content = f"<main>{body}</main>"
    return HTMLResponse(f"<!doctype html><html lang=id><meta charset=utf-8>"
                        f"<meta name=viewport content='width=device-width,initial-scale=1'>"
                        f"<title>{html.escape(title)}</title><style>{CSS}\n{SIDEBAR_CSS}</style>{content}</html>")


class NotLoggedIn(Exception):
    pass


def create_app(rt: Runtime) -> FastAPI:
    st = rt.settings
    if not st.dashboard_password:
        raise RuntimeError("DASHBOARD_PASSWORD wajib diisi di .env sebelum dashboard dijalankan.")
    secret = (st.dashboard_secret or secrets.token_hex(32)).encode()
    fails: dict[str, list[float]] = {}
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    # ---------- auth ----------
    def make_cookie() -> str:
        exp = str(int(time.time()) + SESSION_TTL)
        return f"{exp}.{hmac.new(secret, exp.encode(), hashlib.sha256).hexdigest()}"

    def valid_cookie(c: str | None) -> bool:
        if not c or "." not in c:
            return False
        exp, sig = c.split(".", 1)
        good = hmac.new(secret, exp.encode(), hashlib.sha256).hexdigest()
        return exp.isdigit() and int(exp) > time.time() and hmac.compare_digest(sig, good)

    def guard(request: Request) -> None:
        if not valid_cookie(request.cookies.get("sess")):
            raise NotLoggedIn()

    @app.exception_handler(NotLoggedIn)
    async def _nl(request: Request, exc: NotLoggedIn):
        if request.url.path.startswith(("/api/", "/office/stream", "/office/api/")):
            return JSONResponse({"error": "belum login"}, status_code=401)
        return RedirectResponse("/login", status_code=303)

    @app.get("/healthz")
    def healthz():
        ver_file = ROOT / "VERSION"
        ver = ver_file.read_text(encoding="utf-8").strip() if ver_file.exists() else "0.0.0"
        return {"ok": True, "version": ver, "agents": len(rt.agents)}

    @app.on_event("startup")
    def _on_startup():
        if getattr(rt.settings, "wa_bridge_autostart", True):
            import threading
            threading.Thread(target=lambda: wa_channel.start_bridge_daemon(rt), daemon=True).start()

    # ---------- Virtual Office ----------
    import re as _re
    view_token = st.office_view_token if _re.fullmatch(r"[A-Za-z0-9_-]{16,}", st.office_view_token or "") else ""

    def office_page(mode: str, token: str = "", view: str = "3d") -> HTMLResponse:
        base = "/office" if mode == "owner" else f"/office/v/{token}"
        board = base + "/board" if mode == "viewer" else "/office/board"
        if view == "3d":
            team = ""
            if mode == "owner":
                team = ("Link tim (lihat-saja, tanpa isi pesan): " + (f"<code>/office/v/{html.escape(view_token)}</code>" if view_token
                        else "belum aktif. Isi OFFICE_VIEW_TOKEN (min. 16 karakter) di .env lalu restart.") +
                        " · <a href='/pengetahuan'>Pengetahuan &amp; SOP</a> · <a href='/cases'>Case</a> · <a href='/approvals'>Persetujuan</a>")
            initial_agents = rt.bus.snapshot(mode == "owner")["agents"]
            return HTMLResponse(render_hq(mode, token, board, team, current_path=base, initial_agents=initial_agents))
        body = render_office(BOARD_HTML, mode, token, office_url=base, board_url=base)
        return page("Kantor Virtual", body, nav=True, path=board, mode=mode, token=token)

    STATIC_MIME = {
        ".js": "application/javascript",
        ".css": "text/css",
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".svg": "image/svg+xml",
        ".webp": "image/webp",
        ".ico": "image/x-icon",
        ".txt": "text/plain",
    }

    @app.get("/static/{fname}")
    def static_file(fname: str):
        target = (STATIC / fname).resolve()
        if not target.is_file() or not str(target).startswith(str(STATIC.resolve())):
            raise HTTPException(404)
        ext = target.suffix.lower()
        media_type = STATIC_MIME.get(ext, "application/octet-stream")
        return FileResponse(target, media_type=media_type,
                            headers={"Cache-Control": "public, max-age=300" if ext != ".js" else "no-cache"})

    @app.get("/office", response_class=HTMLResponse)
    def office_owner(request: Request):
        guard(request)
        return office_page("owner")

    @app.get("/office/board", response_class=HTMLResponse)
    def office_owner_board(request: Request):
        guard(request)
        return office_page("owner", view="board")

    def _check_token(token: str) -> None:
        if not view_token or not hmac.compare_digest(token.encode(), view_token.encode()):
            raise HTTPException(404)

    @app.get("/office/v/{token}", response_class=HTMLResponse)
    def office_viewer(token: str):
        _check_token(token)
        return office_page("viewer", token)

    @app.get("/office/v/{token}/board", response_class=HTMLResponse)
    def office_viewer_board(token: str):
        _check_token(token)
        return office_page("viewer", token, view="board")

    def office_state(owner: bool) -> dict:
        from core.scheduler import schedule_list
        from core.tasks import Tasks
        cnt = rt.counters()
        jobs = schedule_list(rt)
        nxt = next((j for j in jobs if j["id"].startswith("rapat:") and j["next"]), None)
        board = rt.tasks.board()
        def tl(rows):
            return [{"id": t["id"], "title": t["title"] if owner else "", "due": t["due"], "owner": rt.alias(t["owner"]),
                     "priority": t["priority"], "status": t["status"]} for t in rows[:12]]
        tasks = {k: tl(board[k]) for k in ("deadline", "nunggu_owner", "ide", "jalan", "backlog")}
        tasks["total_open"] = board["total_open"]
        with rt.bus.lock:
            st = {n: s["status"] for n, s in rt.bus.state.items()}
        working = sum(1 for v in st.values() if v in ("thinking", "tool", "delegating", "chatting"))
        out = {"now": time.time(), "tz": rt.settings.timezone, "owner": owner,
               "tokens": {"in": sum(c["tin"] for c in cnt.values()), "out": sum(c["tout"] for c in cnt.values())},
               "actions": sum(c["actions"] for c in cnt.values()), "active": [working, len(rt.agents)],
               "next_meeting": {"name": nxt["name"], "ts": nxt["next"]} if nxt else None,
               "agents": cnt, "tasks": tasks,
               "crons": jobs,
               "drafts": len(list((rt.vault.root / "SOP" / "_draf").glob("*/*.md")))}
        if owner:
            out["ram_free"] = rt.ram_free()
        return out

    @app.get("/office/api/state")
    def office_api_state(request: Request, v: str = ""):
        if v:
            _check_token(v)
            return office_state(False)
        guard(request)
        return office_state(True)

    @app.post("/api/crons/{job_id:path}/run")
    def api_cron_run(request: Request, job_id: str):
        guard(request)
        from core.scheduler import trigger_job
        try:
            res = trigger_job(rt, job_id)
            return JSONResponse(res)
        except Exception as e:
            return JSONResponse({"error": str(e)}, status_code=400)

    @app.post("/api/crons/add")
    async def api_cron_add(request: Request):
        guard(request)
        from core.scheduler import add_agent_schedule
        try:
            data = await request.json()
            agent = data.get("agent", "").strip()
            sname = data.get("name", "").strip()
            cron_str = data.get("cron", "").strip()
            prompt = data.get("prompt", "").strip()
            if not (agent and sname and cron_str and prompt):
                return JSONResponse({"error": "Seluruh kolom (agen, nama jadwal, cron, prompt) wajib diisi."}, status_code=400)
            res = add_agent_schedule(rt, agent, sname, cron_str, prompt)
            return JSONResponse(res)
        except Exception as e:
            return JSONResponse({"error": str(e)}, status_code=400)

    @app.post("/api/tasks/{tid}/{action}")
    def api_task(request: Request, tid: int, action: str):
        guard(request)
        from core.tasks import TaskError
        status = {"done": "selesai", "open": "backlog", "cancel": "batal"}.get(action)
        if not status:
            return JSONResponse({"error": "aksi tidak valid"}, status_code=400)
        try:
            t = rt.tasks.update(tid, "owner", status=status)
        except TaskError as e:
            return JSONResponse({"error": str(e)}, status_code=400)
        return {"ok": True, "status": t["status"]}

    @app.post("/internal/rapat/{kind}")
    def internal_rapat(request: Request, kind: str):
        tok = rt.settings.internal_token or st.dashboard_secret
        given = request.headers.get("x-internal-token", "")
        if not tok or not hmac.compare_digest(given.encode(), tok.encode()):
            raise HTTPException(404)
        if kind not in ("pagi", "malam"):
            raise HTTPException(400)
        import threading
        threading.Thread(target=rt.run_meeting, args=(kind,), daemon=True).start()
        return {"ok": True, "message": f"Rapat {kind} dimulai"}

    @app.get("/office/stream")
    async def office_stream(request: Request, v: str = ""):
        if v:
            if not view_token or not hmac.compare_digest(v.encode(), view_token.encode()):
                raise HTTPException(404)
            owner = False
        else:
            guard(request)
            owner = True
        if len(rt.bus.subs) >= MAX_STREAMS:
            raise HTTPException(503, "Terlalu banyak penonton")
        return StreamingResponse(sse_stream(rt.bus, owner, request.is_disconnected), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

    @app.get("/login", response_class=HTMLResponse)
    def login_form(err: str = ""):
        msg = f"<p class=warn>{html.escape(err)}</p>" if err else ""
        return page("Masuk", f"<div class=card style='max-width:360px;margin:60px auto'><h1>Masuk</h1>{msg}"
                             "<form method=post action=/login><p><input type=password name=password "
                             "placeholder='Password dashboard' style='width:100%' autofocus></p>"
                             "<button>Masuk</button></form></div>", nav=False)

    @app.post("/login")
    async def login(request: Request):
        ip = request.client.host if request.client else "?"
        now = time.time()
        recent = [t for t in fails.get(ip, []) if now - t < 300]
        if len(recent) >= 5:
            return RedirectResponse("/login?err=Terlalu+banyak+percobaan,+tunggu+5+menit", status_code=303)
        pw = parse_qs((await request.body()).decode()).get("password", [""])[0]
        if hmac.compare_digest(pw.encode(), st.dashboard_password.encode()):
            fails.pop(ip, None)
            resp = RedirectResponse("/", status_code=303)
            resp.set_cookie("sess", make_cookie(), httponly=True, samesite="strict",
                            secure=st.cookie_secure, max_age=SESSION_TTL)
            return resp
        fails[ip] = recent + [now]
        return RedirectResponse("/login?err=Password+salah", status_code=303)

    @app.get("/logout")
    def logout():
        resp = RedirectResponse("/login", status_code=303)
        resp.delete_cookie("sess")
        return resp

    # ---------- halaman ----------
    @app.get("/", response_class=HTMLResponse)
    def home(request: Request):
        guard(request)
        pend = rt.approvals.pending()
        cards = ""
        for name, ag in rt.agents.items():
            n = sum(1 for p in pend if p["agent"] == name)
            badge = f" <span class='badge warn'>{n} menunggu</span>" if n else ""
            cards += (f"<div class=card><b>{html.escape(ag.cfg.title)}</b>{badge}<p class=mut>"
                      f"Model: {html.escape(ag.cfg.model)}<br>{len(ag.tools)} tool · {len(ag.skills.items)} skill · "
                      f"{len(ag.cfg.schedules)} jadwal</p><a href='/a/{name}'>Obrol</a> · <a href='/memory/{name}'>Memori</a></div>")
        return page("Tim", f"<h1>Tim karyawan AI</h1><div class=grid>{cards or '<p>Belum ada agen.</p>'}</div>", path="/")

    @app.get("/a/{name}", response_class=HTMLResponse)
    def chat_page(request: Request, name: str):
        guard(request)
        ag = rt.agents.get(name)
        if not ag:
            raise HTTPException(404)
        js = """
const A=%s, S='web:'+A;const log=document.getElementById('log');
function add(c,t){const d=document.createElement('div');d.className='m '+c;d.textContent=t;log.appendChild(d);d.scrollIntoView()}
fetch('/api/history/'+A).then(r=>r.json()).then(h=>h.forEach(m=>add(m.role=='user'?'u':'a',m.content)));
document.getElementById('f').onsubmit=async e=>{e.preventDefault();const i=document.getElementById('i');const t=i.value.trim();if(!t)return;
i.value='';add('u',t);const w=document.createElement('div');w.className='m a mut';w.textContent='Sedang bekerja...';log.appendChild(w);
try{const r=await fetch('/api/chat/'+A,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({message:t})});
const j=await r.json();w.remove();add('a',j.text||j.error||'(tidak ada jawaban)');
if(j.pending&&j.pending.length){add('a','Menunggu persetujuan: buka halaman Persetujuan.')}}catch(x){w.textContent='Gagal: '+x}};
document.getElementById('rs').onclick=async()=>{await fetch('/api/reset/'+A,{method:'POST'});log.innerHTML=''};
""" % json.dumps(name)
        body = (f"<h1>{html.escape(ag.cfg.title)}</h1><div id=log></div>"
                "<form class=row id=f><input id=i placeholder='Beri tugas...' autocomplete=off>"
                "<button>Kirim</button><button type=button class=sec id=rs>Reset</button></form>"
                f"<script>{js}</script>")
        return page(ag.cfg.title, body, path="/")

    @app.get("/approvals", response_class=HTMLResponse)
    def approvals_page(request: Request):
        guard(request)
        rows = rt.approvals.recent(60)
        tr = ""
        for r in rows:
            act = ""
            if r["status"] == "pending":
                act = (f"<button onclick=\"d({r['id']},'approve')\">Setujui</button> "
                       f"<button class=bad onclick=\"d({r['id']},'reject')\">Tolak</button>")
            ts = datetime.fromtimestamp(r["created"]).strftime("%d/%m %H:%M")
            tr += (f"<tr><td>#{r['id']}<br><span class=mut>{ts}</span></td><td>{html.escape(r['agent'])}</td>"
                   f"<td>{html.escape(r['summary'])}</td><td>{html.escape(r['status'])}</td><td>{act}</td></tr>")
        js = ("async function d(id,a){const r=await fetch('/api/approvals/'+id+'/'+a,{method:'POST'});"
              "const j=await r.json();alert(j.message||j.error||'Selesai');location.reload()}")
        return page("Persetujuan", "<h1>Persetujuan</h1><table><tr><th>No</th><th>Agen</th><th>Aksi</th>"
                                   f"<th>Status</th><th></th></tr>{tr}</table><script>{js}</script>", path="/approvals")

    @app.get("/memory/{name}", response_class=HTMLResponse)
    def memory_page(request: Request, name: str):
        guard(request)
        ag = rt.agents.get(name)
        if not ag:
            raise HTTPException(404)
        facts = rt.db.q("SELECT id, ts, text FROM facts WHERE agent=? ORDER BY id DESC LIMIT 50", (name,))
        fr = "".join(f"<tr><td>#{f['id']}</td><td>{html.escape(f['text'])}</td></tr>" for f in facts)
        js = ("async function sv(){const r=await fetch('/api/memory/%s',{method:'POST',headers:{'Content-Type':'application/json'},"
              "body:JSON.stringify({text:document.getElementById('t').value})});const j=await r.json();alert(j.message||j.error)}" % name)
        body = (f"<h1>Memori: {html.escape(ag.cfg.title)}</h1><p class=mut>Memori utama (MEMORY.md) selalu dibaca agen "
                f"di setiap sesi. Anda boleh mengeditnya langsung.</p><textarea id=t>{html.escape(ag.memory.read_longterm())}</textarea>"
                f"<p><button onclick=sv()>Simpan</button></p><h1>Fakta tersimpan</h1><table>{fr or '<tr><td>Belum ada.</td></tr>'}</table>"
                f"<script>{js}</script>")
        return page("Memori", body, path="/pengetahuan")

    @app.get("/audit", response_class=HTMLResponse)
    def audit_page(request: Request):
        guard(request)
        rows = rt.db.q("SELECT * FROM audit ORDER BY id DESC LIMIT 150")
        tr = "".join(f"<tr><td>{datetime.fromtimestamp(r['ts']).strftime('%d/%m %H:%M:%S')}</td><td>{html.escape(r['agent'] or '')}</td>"
                     f"<td>{html.escape(r['event'])}</td><td>{html.escape(r['detail'] or '')}</td></tr>" for r in rows)
        return page("Audit", f"<h1>Audit log</h1><table><tr><th>Waktu</th><th>Agen</th><th>Peristiwa</th><th>Detail</th></tr>{tr}</table>", path="/audit")

    # ---------- case & artefak ----------
    CST = {"INTAKE": "#8a8f98", "DISCOVERY": "#3d85c6", "STRATEGY_READY": "#b8860b", "SOLUTION_READY": "#d9822b",
           "BUILD_READY": "#238b8b", "VALIDATED": "#3f9a52", "PENDING_APPROVAL": "#c99a00", "ACTIVE": "#1f9d55",
           "MEASURING": "#7b5fc9", "CLOSED": "#6b7280", "BLOCKED": "#c0392b", "REWORK": "#d35400",
           "CANCELLED": "#6b7280", "ROLLED_BACK": "#a93226"}

    def chip(status: str) -> str:
        return f"<span class=badge style='background:{CST.get(status, '#555')};color:#fff'>{html.escape(status)}</span>"

    def when(ts) -> str:
        return datetime.fromtimestamp(ts).strftime("%d/%m %H:%M") if ts else "-"

    @app.get("/cases", response_class=HTMLResponse)
    def cases_page(request: Request):
        guard(request)
        rows = rt.wf.list_cases()
        tr = "".join(f"<tr><td><a href='/cases/{r['id']}'>{r['id']}</a></td><td>{chip(r['status'])}</td><td>{html.escape(r['title'])}</td>"
                     f"<td>{html.escape(r['owner'])}</td><td>{r['budget_limit']:,.0f}</td><td>{when(r['updated'])}</td></tr>" for r in rows)
        esc = rt.db.q("SELECT COUNT(*) n FROM artifacts WHERE status='escalated'")[0]["n"]
        note = f"<p class=warn>{esc} artefak dieskalasi (keyakinan rendah) menunggu keputusan Anda.</p>" if esc else ""
        return page("Case", f"<h1>Case</h1>{note}<p class=mut>Case dibuka oleh N.A.T.A. dari mandat Anda (lewat Telegram atau obrolan).</p>"
                            f"<table><tr><th>ID</th><th>Status</th><th>Judul</th><th>Penanggung jawab</th><th>Batas biaya</th><th>Update</th></tr>{tr or '<tr><td colspan=6>Belum ada case.</td></tr>'}</table>", path="/cases")

    @app.get("/cases/{cid}", response_class=HTMLResponse)
    def case_detail(request: Request, cid: str):
        guard(request)
        c = rt.wf.get_case(cid)
        if not c:
            raise HTTPException(404)
        arts = rt.wf.list_artifacts(c["id"], include_old=True)
        tr = ""
        for a in arts:
            act = ""
            if a["status"] == "escalated":
                act = (f"<button onclick=\"r({a['id']},'accept')\">Terima</button> "
                       f"<button class=bad onclick=\"r({a['id']},'return')\">Kembalikan</button>")
            tr += (f"<tr><td><a href='/artifacts/{a['id']}'>#{a['id']}</a></td><td>{html.escape(a['type'])} v{a['version']}</td><td>{html.escape(a['producer'])}</td>"
                   f"<td>{html.escape(a['status'])}</td><td>{a['confidence']:.2f}</td><td>{html.escape(a['summary'])}</td><td>{act}</td></tr>")
        gates = rt.db.q("SELECT * FROM case_gates WHERE case_id=? ORDER BY id DESC", (c["id"],))
        gr = "".join(f"<tr><td>{html.escape(g['gate'])}</td><td>{html.escape(g['approved_by'])}</td><td>{g['budget']:,.0f}</td>"
                     f"<td>{html.escape(g['versions'])}</td><td>{when(g['ts'])} → {when(g['expires'])}</td></tr>" for g in gates)
        log = rt.db.q("SELECT * FROM case_log WHERE case_id=? ORDER BY id DESC LIMIT 80", (c["id"],))
        lr = "".join(f"<tr><td>{when(l['ts'])}</td><td>{html.escape(l['actor'])}</td><td>{html.escape(l['event'])}</td><td>{html.escape(l['detail'] or '')}</td></tr>" for l in log)
        js = ("async function r(id,a){const x=await fetch('/api/artifacts/'+id+'/resolve/'+a,{method:'POST'});const j=await x.json();alert(j.message||j.error);location.reload()}")
        body = (f"<h1>{html.escape(c['id'])} {chip(c['status'])}</h1><p><b>{html.escape(c['title'])}</b><br>Tujuan: {html.escape(c['objective'])}<br>"
                f"<span class=mut>Penanggung jawab: {html.escape(c['owner'])} · Batas biaya {c['budget_limit']:,.0f} · Tenant {html.escape(c['tenant_id'])}</span></p>"
                f"<h1>Artefak</h1><table><tr><th>ID</th><th>Tipe</th><th>Oleh</th><th>Status</th><th>Yakin</th><th>Ringkasan</th><th></th></tr>{tr or '<tr><td colspan=7>Belum ada.</td></tr>'}</table>"
                f"<h1 style='margin-top:20px'>Persetujuan gerbang</h1><table><tr><th>Gerbang</th><th>Oleh</th><th>Anggaran</th><th>Versi terikat</th><th>Berlaku</th></tr>{gr or '<tr><td colspan=5>Belum ada.</td></tr>'}</table>"
                f"<h1 style='margin-top:20px'>Jejak</h1><table><tr><th>Waktu</th><th>Pelaku</th><th>Peristiwa</th><th>Detail</th></tr>{lr}</table><script>{js}</script>")
        return page(c["id"], body, path="/cases")

    # ---------- repository artefak & file output ----------
    @app.get("/artifacts", response_class=HTMLResponse)
    def artifacts_browser_page(request: Request):
        guard(request)
        from core.config import ROOT, get_daily_artifact_dir
        daily_dir = get_daily_artifact_dir(ROOT, rt.settings.timezone)
        art_root = ROOT / "Artifact"

        # Cari semua folder tanggal
        dates = []
        if art_root.exists():
            for d in sorted(art_root.iterdir(), reverse=True):
                if d.is_dir() and _re.match(r"^\d{4}-\d{2}-\d{2}$", d.name):
                    files = [f for f in sorted(d.iterdir()) if f.is_file() and not f.name.startswith(".")]
                    dates.append({"date": d.name, "path": d, "files": files})

        cards_html = ""
        for item in dates:
            d_name = item["date"]
            files = item["files"]
            f_rows = ""
            for f in files:
                sz = f.stat().st_size
                sz_str = f"{sz / 1024:.1f} KB" if sz > 1024 else f"{sz} B"
                mtime = datetime.fromtimestamp(f.stat().st_mtime).strftime("%H:%M:%S")
                f_ext = f.suffix.lower()
                icon = "📘 " if f_ext == ".docx" else ("📗 " if f_ext == ".xlsx" else ("📊 " if f_ext == ".csv" else "📄 "))
                type_badge = f"<span class='badge' style='font-size:11px;margin-left:6px'>{f_ext.upper().lstrip('.')}</span>"
                f_rows += (
                    f"<tr>"
                    f"<td>{icon}<a href='/artifacts/view/{d_name}/{html.escape(f.name)}'><b>{html.escape(f.name)}</b></a>{type_badge}</td>"
                    f"<td class=mut>{sz_str}</td>"
                    f"<td class=mut>{mtime}</td>"
                    f"<td><a href='/artifacts/download/{d_name}/{html.escape(f.name)}' class='badge'>Unduh</a></td>"
                    f"</tr>"
                )
            if not f_rows:
                f_rows = "<tr><td colspan=4 class=mut>Belum ada file di folder tanggal ini.</td></tr>"

            cards_html += (
                f"<div class=card style='margin-bottom:18px'>"
                f"<div style='display:flex;justify-content:space-between;align-items:center;margin-bottom:10px'>"
                f"<h2>📁 {d_name} {'<span class=badge>Hari Ini</span>' if d_name == daily_dir.name else ''}</h2>"
                f"<span class=mut>{len(files)} file</span>"
                f"</div>"
                f"<table><tr><th>Nama File</th><th>Ukuran</th><th>Waktu</th><th>Aksi</th></tr>{f_rows}</table>"
                f"</div>"
            )

        if not cards_html:
            cards_html = "<div class=card><p class=mut>Folder Artifact masih kosong. Ketika tim bekerja, seluruh file output dan laporan otomatis masuk ke sini.</p></div>"

        body = (
            f"<h1>📁 Repository Artifact AI Office</h1>"
            f"<p class=mut>Lokasi fisik: <code>{html.escape(str(art_root.resolve()))}</code><br>"
            f"Folder tanggal aktif hari ini: <code>{html.escape(daily_dir.name)}</code></p>"
            f"{cards_html}"
        )
        return page("Artifacts", body, path="/artifacts")

    @app.get("/artifacts/view/{date_str}/{filename:path}", response_class=HTMLResponse)
    def artifact_view_file(request: Request, date_str: str, filename: str):
        guard(request)
        from core.config import ROOT
        target = (ROOT / "Artifact" / date_str / filename).resolve()
        if not target.is_relative_to((ROOT / "Artifact").resolve()) or not target.is_file():
            raise HTTPException(404, "File tidak ditemukan")

        f_ext = target.suffix.lower()
        if f_ext == ".docx":
            from core.office_docs import read_docx_text
            content = read_docx_text(target)
            icon = "📘"
            fmt_desc = "Dokumen Microsoft Word (.docx) — Pratinjau teks"
        elif f_ext == ".xlsx":
            from core.office_docs import read_xlsx_text
            content = read_xlsx_text(target)
            icon = "📗"
            fmt_desc = "Spreadsheet Microsoft Excel (.xlsx) — Pratinjau tabel"
        else:
            content = target.read_text(encoding="utf-8", errors="replace")
            icon = "📄"
            fmt_desc = "Berkas Teks / Markdown"

        body = (
            f"<p><a href='/artifacts'>← Kembali ke Artifacts</a></p>"
            f"<h1>{icon} {html.escape(filename)}</h1>"
            f"<p class=mut>{fmt_desc} · Folder: {html.escape(date_str)} · Ukuran: {target.stat().st_size} bytes · "
            f"<a href='/artifacts/download/{date_str}/{html.escape(filename)}' class='badge' style='font-size:13px;padding:5px 12px'>⬇️ Unduh File Asli</a></p>"
            f"<pre style='white-space:pre-wrap;background:var(--card);border:1px solid var(--bd);border-radius:8px;padding:14px;font-family:ui-monospace,monospace'>{html.escape(content)}</pre>"
        )
        return page(f"Artifact: {filename}", body, path="/artifacts")

    @app.get("/artifacts/download/{date_str}/{filename:path}")
    def artifact_download_file(request: Request, date_str: str, filename: str):
        guard(request)
        from core.config import ROOT
        target = (ROOT / "Artifact" / date_str / filename).resolve()
        if not target.is_relative_to((ROOT / "Artifact").resolve()) or not target.is_file():
            raise HTTPException(404, "File tidak ditemukan")
        return FileResponse(path=str(target), filename=target.name)

    @app.get("/artifacts/{aid:int}", response_class=HTMLResponse)
    def artifact_page(request: Request, aid: int):
        guard(request)
        a = rt.wf.get_artifact(aid)
        if not a:
            raise HTTPException(404)
        meta = (f"{a['type']} v{a['version']} · oleh {a['producer']} · status {a['status']} · keyakinan {a['confidence']:.2f} · {a['classification']}")
        body = (f"<h1>Artefak #{a['id']}</h1><p><a href='/cases/{html.escape(a['case_id'])}'>← {html.escape(a['case_id'])}</a></p><p class=mut>{html.escape(meta)}</p>"
                f"<p>{html.escape(a['summary'])}</p><p class=mut>Bukti: {html.escape(json.dumps(a['evidence'], ensure_ascii=False))}<br>"
                f"Asumsi: {html.escape(json.dumps(a['assumptions'], ensure_ascii=False))}<br>Catatan peninjau: {html.escape(a['review_note'] or '-')}</p>"
                f"<pre style='white-space:pre-wrap;background:var(--card);border:1px solid var(--bd);border-radius:8px;padding:12px'>{html.escape(a['body'])}</pre>")
        return page(f"Artefak #{a['id']}", body, path="/cases")

    # ---------- pengetahuan (vault Obsidian & SOP / Memori RAG) ----------
    @app.get("/pengetahuan", response_class=HTMLResponse)
    def knowledge_page(request: Request, tab: str = "klien"):
        guard(request)
        body = render_knowledge_page(rt, active_tab=tab)
        return page("Memori (RAG)", body, path="/pengetahuan")

    # ---------- WhatsApp Bridge & RAG Assistant ----------
    # ---------- CRM Rekrutmen (Kandidat Luminous Cafe) ----------
    @app.get("/crm", response_class=HTMLResponse)
    def crm_page(request: Request):
        guard(request)
        body = render_crm_page(rt)
        return page("CRM Rekrutmen", body, path="/crm")

    @app.get("/whatsapp", response_class=HTMLResponse)
    def whatsapp_page(request: Request):
        guard(request)
        body = render_whatsapp_page(rt)
        return page("WhatsApp Bridge", body, path="/whatsapp")

    @app.get("/api/knowledge/doc/{folder}/{filename}")
    def api_knowledge_get_doc(request: Request, folder: str, filename: str):
        guard(request)
        f_norm = folder.strip().lower()
        if f_norm not in ("klien", "konteks"):
            return JSONResponse({"error": "Folder tidak valid"}, status_code=400)
        clean_name = Path(filename).name
        if not clean_name.endswith(".md"):
            return JSONResponse({"error": "Hanya file .md yang didukung"}, status_code=400)
        target_dir = rt.vault.root / ("Klien" if f_norm == "klien" else "Konteks")
        file_path = target_dir / clean_name
        if not file_path.is_file():
            return JSONResponse({"error": "File tidak ditemukan"}, status_code=404)
        from core.vault import split_front
        text = file_path.read_text(encoding="utf-8", errors="replace")
        meta, doc_body = split_front(text)
        tags = meta.get("tags") or []
        if isinstance(tags, str):
            tags = [t.strip() for t in tags.split(",") if t.strip()]
        return {
            "title": meta.get("title") or clean_name.replace(".md", ""),
            "kategori": meta.get("kategori") or "",
            "tags": tags,
            "body": doc_body,
        }

    @app.post("/api/knowledge/save")
    async def api_knowledge_save(request: Request):
        guard(request)
        try:
            data = await request.json()
        except Exception:
            return JSONResponse({"error": "Format JSON tidak valid"}, status_code=400)
        folder = (data.get("folder") or "").strip().lower()
        filename = (data.get("filename") or "").strip()
        title = (data.get("title") or "").strip()
        kategori = (data.get("kategori") or "").strip()
        tags_raw = data.get("tags") or ""
        content = (data.get("content") or "").strip()

        if folder not in ("klien", "konteks"):
            return JSONResponse({"error": "Folder harus 'klien' atau 'konteks'"}, status_code=400)
        if not filename or not content:
            return JSONResponse({"error": "Nama file dan isi dokumen wajib diisi"}, status_code=400)

        import re
        clean_name = Path(filename).name
        if not clean_name.endswith(".md"):
            clean_name += ".md"
        stem = clean_name[:-3]
        stem = re.sub(r"[^a-zA-Z0-9_\- ]", "_", stem).strip()
        if not stem:
            return JSONResponse({"error": "Nama file tidak valid"}, status_code=400)
        clean_name = f"{stem}.md"

        target_dir = rt.vault.root / ("Klien" if folder == "klien" else "Konteks")
        target_dir.mkdir(parents=True, exist_ok=True)
        file_path = target_dir / clean_name

        if isinstance(tags_raw, list):
            tags = [str(t).strip() for t in tags_raw if str(t).strip()]
        else:
            tags = [t.strip() for t in str(tags_raw).split(",") if t.strip()]

        from core.vault import with_front
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
        meta = {
            "title": title or stem.replace("_", " "),
            "type": folder,
            "kategori": kategori or ("Klien Aktif" if folder == "klien" else "Pedoman"),
            "tags": tags,
            "diperbarui": now_str,
        }
        full_content = with_front(meta, content)
        file_path.write_text(full_content, encoding="utf-8")
        rt.vault.refresh(force=True)

        return {"ok": True, "message": "Dokumen berhasil disimpan dan diindeks ke RAG", "filename": clean_name}

    @app.delete("/api/knowledge/doc/{folder}/{filename}")
    def api_knowledge_delete(request: Request, folder: str, filename: str):
        guard(request)
        f_norm = folder.strip().lower()
        if f_norm not in ("klien", "konteks"):
            return JSONResponse({"error": "Folder tidak valid"}, status_code=400)
        clean_name = Path(filename).name
        if clean_name == "_Inti.md":
            return JSONResponse({"error": "File _Inti.md adalah konteks inti dan tidak dapat dihapus"}, status_code=403)
        target_dir = rt.vault.root / ("Klien" if f_norm == "klien" else "Konteks")
        file_path = target_dir / clean_name
        if not file_path.is_file():
            return JSONResponse({"error": "File tidak ditemukan"}, status_code=404)
        file_path.unlink()
        rt.vault.refresh(force=True)
        return {"ok": True, "message": f"Dokumen {clean_name} berhasil dihapus"}

    @app.get("/api/knowledge/search")
    def api_knowledge_search(request: Request):
        guard(request)
        q = (request.query_params.get("q") or "").strip()
        if not q:
            return {"hits": []}
        rows = rt.vault.search(q, k=8)
        hits = []
        for r in rows:
            hits.append({
                "path": r.get("path", ""),
                "title": r.get("title") or r.get("path", ""),
                "snippet": r.get("snip", ""),
                "score": float(r.get("s", 0.0)) if r.get("s") is not None else 0.0,
            })
        return {"hits": hits}

    @app.post("/api/skills/{author}/{name}/{action}")
    def api_skill(request: Request, author: str, name: str, action: str):
        guard(request)
        from core.team_tools import approve_skill
        from core.tools import ToolError
        if action not in ("approve", "reject") or author not in rt.agents or not _re.fullmatch(r"[a-z0-9-]{3,60}", name):
            return JSONResponse({"error": "aksi tidak valid"}, status_code=400)
        try:
            msg = approve_skill(rt.vault, name, author, action == "approve", "Owner (dashboard)")
        except ToolError as e:
            return JSONResponse({"error": str(e)}, status_code=400)
        rt.library.reload(force=True)
        return {"message": msg}

    # ---------- WhatsApp Bridge & RAG Endpoints ----------
    @app.post("/api/whatsapp/incoming")
    async def api_wa_incoming(request: Request):
        try:
            payload = await request.json()
        except Exception:
            return JSONResponse({"error": "Format JSON tidak valid"}, status_code=400)
        res = wa_channel.process_incoming_whatsapp(rt, payload)
        return res

    @app.get("/api/whatsapp/status")
    def api_wa_status(request: Request):
        guard(request)
        return wa_channel.get_bridge_status(rt)

    @app.post("/api/whatsapp/daemon/start")
    def api_wa_daemon_start(request: Request):
        guard(request)
        return wa_channel.start_bridge_daemon(rt)

    @app.post("/api/whatsapp/reconnect")
    def api_wa_reconnect(request: Request):
        guard(request)
        return wa_channel.reconnect_bridge(rt)

    @app.post("/api/whatsapp/logout")
    def api_wa_logout(request: Request):
        guard(request)
        return wa_channel.logout_bridge(rt)

    @app.post("/api/whatsapp/stop")
    def api_wa_stop(request: Request):
        guard(request)
        return wa_channel.stop_bridge(rt)

    @app.get("/api/whatsapp/chats")
    def api_wa_chats(request: Request):
        guard(request)
        rows = rt.db.q("SELECT * FROM whatsapp_chats ORDER BY id DESC LIMIT 50")
        return {"chats": rows}

    @app.post("/api/whatsapp/test-chat")
    async def api_wa_test_chat(request: Request):
        guard(request)
        try:
            data = await request.json()
        except Exception:
            return JSONResponse({"error": "Format JSON tidak valid"}, status_code=400)
        msg = (data.get("message") or "").strip()
        name = (data.get("name") or "Penguji").strip()
        if not msg:
            return JSONResponse({"error": "Pesan tidak boleh kosong"}, status_code=400)
        sim_payload = {
            "remoteJid": "simulated_client@s.whatsapp.net",
            "text": msg,
            "pushName": name
        }
        res = wa_channel.process_incoming_whatsapp(rt, sim_payload)
        return res

    # ---------- CRM Rekrutmen Endpoints ----------
    @app.get("/api/crm/contacts")
    def api_crm_contacts(request: Request):
        guard(request)
        contacts = rt.db.q("SELECT * FROM crm_contacts ORDER BY updated_at DESC")
        return {"contacts": contacts}

    @app.get("/api/crm/contact/{remote_jid:path}/messages")
    def api_crm_messages(request: Request, remote_jid: str):
        guard(request)
        clean_jid = unquote(remote_jid)
        msgs = rt.db.q(
            "SELECT * FROM whatsapp_chats WHERE remote_jid=? ORDER BY id ASC",
            (clean_jid,)
        )
        return {"messages": msgs}

    @app.post("/api/crm/contact/{remote_jid:path}/mode")
    async def api_crm_toggle_mode(request: Request, remote_jid: str):
        guard(request)
        clean_jid = unquote(remote_jid)
        try:
            data = await request.json()
        except Exception:
            return JSONResponse({"error": "Format JSON tidak valid"}, status_code=400)
        mode = (data.get("mode") or "").strip().lower()
        if mode not in ("ai", "manual"):
            return JSONResponse({"error": "Mode harus 'ai' atau 'manual'"}, status_code=400)
        rt.db.x(
            "UPDATE crm_contacts SET reply_mode=?, updated_at=? WHERE remote_jid=?",
            (mode, time.time(), clean_jid)
        )
        mode_label = "Balas Manual Manusia" if mode == "manual" else "Auto-Reply AI (Lin)"
        rt.bus.feed_item("tool", "lin", f"Mode CRM Diubah", f"Kontak {clean_jid} diubah ke {mode_label}")
        return {"ok": True, "mode": mode}

    @app.post("/api/crm/contact/{remote_jid:path}/status")
    async def api_crm_change_status(request: Request, remote_jid: str):
        guard(request)
        clean_jid = unquote(remote_jid)
        try:
            data = await request.json()
        except Exception:
            return JSONResponse({"error": "Format JSON tidak valid"}, status_code=400)
        status = (data.get("status") or "").strip().lower()
        if status not in ("inquiry", "handover", "screening", "interview", "accepted", "rejected"):
            return JSONResponse({"error": "Status tidak valid"}, status_code=400)
        rt.db.x(
            "UPDATE crm_contacts SET status=?, updated_at=? WHERE remote_jid=?",
            (status, time.time(), clean_jid)
        )
        rt.bus.feed_item("tool", "lin", f"Status CRM Diubah", f"Kontak {clean_jid} diubah status menjadi {status}")
        return {"ok": True, "status": status}

    @app.post("/api/crm/contact/{remote_jid:path}/position")
    async def api_crm_update_position(request: Request, remote_jid: str):
        guard(request)
        clean_jid = unquote(remote_jid)
        try:
            data = await request.json()
        except Exception:
            return JSONResponse({"error": "Format JSON tidak valid"}, status_code=400)
        pos = (data.get("position") or "").strip()
        rt.db.x(
            "UPDATE crm_contacts SET applied_position=?, updated_at=? WHERE remote_jid=?",
            (pos, time.time(), clean_jid)
        )
        return {"ok": True, "position": pos}

    @app.post("/api/crm/contact/{remote_jid:path}/send-manual")
    async def api_crm_send_manual(request: Request, remote_jid: str):
        guard(request)
        clean_jid = unquote(remote_jid)
        try:
            data = await request.json()
        except Exception:
            return JSONResponse({"error": "Format JSON tidak valid"}, status_code=400)
        text = (data.get("text") or "").strip()
        if not text:
            return JSONResponse({"error": "Teks balasan tidak boleh kosong"}, status_code=400)

        # Kirim melalui Baileys Bridge
        sent = wa_channel.send_wa_message(rt, clean_jid, text)

        # Ambil nama kontak dari CRM
        c_row = rt.db.q("SELECT name, phone FROM crm_contacts WHERE remote_jid=?", (clean_jid,))
        c_name = c_row[0]["name"] if c_row else "Pelamar"
        c_phone = c_row[0]["phone"] if c_row else clean_jid.split("@")[0]

        # Catat pesan keluar ke database
        rt.db.x(
            """INSERT INTO whatsapp_chats(ts, remote_jid, phone, name, incoming_text, reply_text, agent, status)
               VALUES (?,?,?,?,?,?,?,?)""",
            (time.time(), clean_jid, c_phone, c_name, "", text, "human", "delivered" if sent else "sent_attempt")
        )

        # Update last_message di CRM
        rt.db.x(
            "UPDATE crm_contacts SET last_message=?, last_ts=?, updated_at=? WHERE remote_jid=?",
            (f"Tim: {text[:60]}", time.time(), time.time(), clean_jid)
        )

        rt.bus.feed_item("reply", "lin", f"Balasan Manual Terkirim", f"Tim membalas ke {c_name} ({c_phone}): '{text[:60]}'")
        return {"ok": True, "sent": sent}

    # ---------- API ----------
    @app.post("/api/office/action")
    async def api_office_action(request: Request):
        guard(request)
        body = await request.json()
        agent = body.get("agent", "ming")
        spot = body.get("spot", "cat")
        text = body.get("text", "")
        duration = int(body.get("duration", 60))
        res = rt.trigger_office_action(agent, spot, text, duration)
        return res


    @app.post("/api/chat/{name}")
    async def api_chat(request: Request, name: str):
        guard(request)
        if name not in rt.agents:
            return JSONResponse({"error": "agen tidak ada"}, status_code=404)
        body = await request.json()
        msg = (body.get("message") or "").strip()
        mode = (body.get("mode") or "").strip().lower()
        if not msg:
            return JSONResponse({"error": "pesan kosong"}, status_code=400)

        effective_msg = msg
        is_orch = (name == rt.orchestrator or name == "nata")
        if is_orch:
            if mode == "plan":
                effective_msg = (
                    "[MODE: PLAN]\n"
                    "You are operating in PLAN MODE. Do NOT delegate tasks to team members yet (do NOT call `delegasi_ke`).\n"
                    "1. Analyze this user request, break it down into clear, structured milestones or steps, and identify which specialized agents and skills will handle each step.\n"
                    "2. Ask any clarifying questions if necessary.\n"
                    "3. Explicitly ask the user if they are satisfied with the plan and ready to switch to BUILD MODE to begin execution.\n"
                    "- Note: If the user asks for a physical office action or break (e.g. playing with Mochi the cat, drinking coffee, relaxing on the sofa/beanbag, checking window/board, or returning to desk), call `aksi_kantor(lokasi=...)` immediately.\n\n"
                    f"User Request: {msg}"
                )
            elif mode == "build":
                effective_msg = (
                    "[MODE: BUILD]\n"
                    "You are operating in BUILD MODE. Proceed with execution!\n"
                    "1. Immediately delegate the necessary sub-tasks to the appropriate specialized team agent using `delegasi_ke`.\n"
                    "2. In your final response text, do NOT say 'Task delegated to...' because the task has already been completed by the team member. Instead, announce that the team has completed the deliverables.\n"
                    "3. All output deliverables, files, and reports must be stored in the 'Artifact/<YYYY-MM-DD>/' folder inside karyawan-ai (check or create the current date folder e.g. Artifact/2026-10-15/). Summarize the team's deliverables and key findings clearly, and provide the exact local file paths in 'Artifact/<YYYY-MM-DD>/' so the user can open and inspect them in File Explorer.\n\n"
                    f"User Request: {msg}"
                )

        from starlette.concurrency import run_in_threadpool
        res = await run_in_threadpool(rt.chat, name, f"web:{name}", effective_msg)
        return {"text": res.text, "pending": res.pending, "mode": mode, "raw_message": msg}

    @app.get("/api/history/{name}")
    def api_history(request: Request, name: str):
        guard(request)
        if name not in rt.agents:
            return JSONResponse({"error": "agen tidak ada"}, status_code=404)
        out = []
        for m in rt.agents[name]._history(f"web:{name}"):
            if m.get("role") in ("user", "assistant") and m.get("content"):
                c = m["content"]
                if m["role"] == "user" and "User Request: " in c:
                    c = c.split("User Request: ", 1)[-1].strip()
                out.append({"role": m["role"], "content": c})
            elif m.get("tool_calls"):
                for tc in m["tool_calls"]:
                    fn = tc.get("function", {})
                    if fn.get("name") == "delegasi_ke":
                        try:
                            args = json.loads(fn.get("arguments") or "{}")
                            out.append({
                                "role": "delegation",
                                "agent": name,
                                "to": args.get("agen", ""),
                                "content": args.get("tugas", "")
                            })
                        except Exception:
                            pass
        return out[-30:]

    @app.post("/api/reset/{name}")
    def api_reset(request: Request, name: str):
        guard(request)
        if name in rt.agents:
            rt.reset(name, f"web:{name}")
        return {"ok": True}

    @app.post("/api/approvals/{aid}/{action}")
    def api_decide(request: Request, aid: int, action: str):
        guard(request)
        if action not in ("approve", "reject"):
            return JSONResponse({"error": "aksi tidak valid"}, status_code=400)
        res = rt.decide(aid, action == "approve", by="dashboard")
        if isinstance(res, str):
            return {"message": res}
        return {"message": "Diproses. Jawaban agen: " + (res.text or "-")[:500]}

    @app.post("/api/artifacts/{aid}/resolve/{action}")
    def api_resolve(request: Request, aid: int, action: str):
        guard(request)
        if action not in ("accept", "return"):
            return JSONResponse({"error": "aksi tidak valid"}, status_code=400)
        return {"message": rt.wf.resolve_escalation(aid, action == "accept", "dashboard")}

    @app.post("/api/memory/{name}")
    async def api_memory(request: Request, name: str):
        guard(request)
        if name not in rt.agents:
            return JSONResponse({"error": "agen tidak ada"}, status_code=404)
        text = (await request.json()).get("text", "")
        msg = rt.agents[name].memory.replace_longterm(text)
        rt.db.audit(name, "dashboard", "memory_edit", msg)
        return {"message": msg}

    # ---------- Settings & Credentials ----------
    @app.get("/settings")
    def settings_redirect():
        return RedirectResponse("/settings/credentials", status_code=303)

    @app.get("/settings/credentials", response_class=HTMLResponse)
    def settings_credentials(request: Request):
        guard(request)
        return HTMLResponse(render_credentials_page(rt))

    @app.get("/settings/password", response_class=HTMLResponse)
    def settings_password(request: Request):
        guard(request)
        return HTMLResponse(render_password_page(rt))

    @app.get("/settings/quotas", response_class=HTMLResponse)
    def settings_quotas(request: Request):
        guard(request)
        return HTMLResponse(render_quotas_page(rt))

    @app.get("/settings/telegram", response_class=HTMLResponse)
    def settings_telegram(request: Request):
        guard(request)
        return HTMLResponse(render_telegram_page(rt))

    @app.get("/api/llm-status")
    def api_llm_status():
        active = connections.list_connections(rt.db)
        active_conns = [c for c in active if c["active"] and c["api_key"]]
        clients = list(getattr(rt.llm, "clients", {}).keys())
        connected = bool(active_conns) or bool(clients)
        prov = ", ".join(c["provider"].upper() for c in active_conns) if active_conns else ", ".join(clients).upper()
        return {"connected": connected, "provider": prov}

    @app.get("/api/connections")
    def api_get_connections(request: Request):
        guard(request)
        rows = connections.list_connections(rt.db)
        out = []
        for r in rows:
            out.append({
                "id": r["id"],
                "name": r["name"],
                "provider": r["provider"],
                "api_key_masked": connections.mask_key(r["api_key"]),
                "base_url": r["base_url"],
                "active": r["active"],
                "created": r["created"],
                "updated": r["updated"],
            })
        return out

    @app.get("/api/connections/{cid}")
    def api_get_connection(request: Request, cid: int):
        guard(request)
        c = connections.get_connection(rt.db, cid)
        if not c:
            raise HTTPException(404, "Connection not found")
        return {
            "id": c["id"],
            "name": c["name"],
            "provider": c["provider"],
            "api_key": c["api_key"],
            "base_url": c["base_url"],
            "active": c["active"],
        }

    @app.post("/api/connections")
    async def api_create_connection(request: Request):
        guard(request)
        data = await request.json()
        name = (data.get("name") or "").strip()
        provider = (data.get("provider") or "").strip()
        key = (data.get("api_key") or "").strip()
        url = (data.get("base_url") or "").strip()
        active = bool(data.get("active", True))
        if not name or not provider or not key:
            return JSONResponse({"error": "Name, provider, and API key are required."}, status_code=400)
        conn = connections.create_connection(rt.db, name, provider, key, url, active)
        connections.sync_to_runtime(rt)
        return {"ok": True, "connection": conn}

    @app.put("/api/connections/{cid}")
    async def api_update_connection(request: Request, cid: int):
        guard(request)
        data = await request.json()
        name = data.get("name")
        provider = data.get("provider")
        key = data.get("api_key")
        url = data.get("base_url")
        active = data.get("active")
        conn = connections.update_connection(rt.db, cid, name, provider, key, url, active)
        if not conn:
            return JSONResponse({"error": "Connection not found"}, status_code=404)
        connections.sync_to_runtime(rt)
        return {"ok": True, "connection": conn}

    @app.delete("/api/connections/{cid}")
    def api_delete_connection(request: Request, cid: int):
        guard(request)
        ok = connections.delete_connection(rt.db, cid)
        if not ok:
            return JSONResponse({"error": "Connection not found"}, status_code=404)
        connections.sync_to_runtime(rt)
        return {"ok": True}

    @app.post("/api/connections/{cid}/toggle")
    def api_toggle_connection(request: Request, cid: int):
        guard(request)
        conn = connections.toggle_connection(rt.db, cid)
        if not conn:
            return JSONResponse({"error": "Connection not found"}, status_code=404)
        connections.sync_to_runtime(rt)
        return {"ok": True, "active": bool(conn["active"])}

    @app.post("/api/connections/test")
    async def api_test_connection(request: Request):
        guard(request)
        data = await request.json()
        provider = data.get("provider", "")
        key = data.get("api_key", "")
        url = data.get("base_url", "")
        from starlette.concurrency import run_in_threadpool
        ok, msg = await run_in_threadpool(connections.test_connection, provider, key, url)
        if ok:
            return {"ok": True, "message": msg}
        return {"ok": False, "error": msg}

    @app.post("/api/settings/password")
    async def api_change_password(request: Request):
        guard(request)
        data = await request.json()
        cur = data.get("current", "")
        new_pw = data.get("new_password", "")
        if cur != rt.settings.dashboard_password:
            return JSONResponse({"error": "Current password is incorrect."}, status_code=400)
        if not new_pw or len(new_pw) < 4:
            return JSONResponse({"error": "New password must be at least 4 characters."}, status_code=400)
        rt.settings.dashboard_password = new_pw
        env_file = ROOT / ".env"
        if env_file.exists():
            txt = env_file.read_text(encoding="utf-8")
            if "DASHBOARD_PASSWORD=" in txt:
                lines = [f"DASHBOARD_PASSWORD={new_pw}" if l.startswith("DASHBOARD_PASSWORD=") else l for l in txt.splitlines()]
                env_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return {"ok": True}

    @app.post("/api/settings/telegram")
    async def api_settings_telegram(request: Request):
        guard(request)
        data = await request.json()
        token = (data.get("token") or "").strip()
        owner_raw = str(data.get("owner_chat_id") or "").strip()
        coworkers_raw = str(data.get("coworker_chat_ids") or "").strip()

        import re
        owner_id = int(owner_raw) if owner_raw.lstrip("-").isdigit() else None
        coworker_ids = [int(x) for x in re.split(r"[,\s]+", coworkers_raw) if x.lstrip("-").isdigit()]
        allowed_ids = ([owner_id] if owner_id else []) + [x for x in coworker_ids if x != owner_id]

        # Simpan ke .env
        env_file = ROOT / ".env"
        if env_file.exists():
            txt = env_file.read_text(encoding="utf-8")
            if "TELEGRAM_TOKEN_NATA=" in txt:
                txt = re.sub(r"TELEGRAM_TOKEN_NATA=.*", f"TELEGRAM_TOKEN_NATA={token}", txt)
            else:
                txt += f"\nTELEGRAM_TOKEN_NATA={token}\n"

            owner_val = str(owner_id or "")
            if "TELEGRAM_OWNER_ID=" in txt:
                txt = re.sub(r"TELEGRAM_OWNER_ID=.*", f"TELEGRAM_OWNER_ID={owner_val}", txt)
            else:
                txt += f"\nTELEGRAM_OWNER_ID={owner_val}\n"

            cids_str = ",".join(str(x) for x in allowed_ids)
            if "TELEGRAM_ALLOWED_IDS=" in txt:
                txt = re.sub(r"TELEGRAM_ALLOWED_IDS=.*", f"TELEGRAM_ALLOWED_IDS={cids_str}", txt)
            else:
                txt += f"\nTELEGRAM_ALLOWED_IDS={cids_str}\n"
            env_file.write_text(txt, encoding="utf-8")

        os.environ["TELEGRAM_TOKEN_NATA"] = token
        os.environ["TELEGRAM_OWNER_ID"] = str(owner_id or "")
        os.environ["TELEGRAM_ALLOWED_IDS"] = ",".join(str(x) for x in allowed_ids)

        # Perbarui runtime & agen orkestrator
        rt.settings.telegram_owner_id = owner_id
        if rt.orchestrator and rt.orchestrator in rt.agents:
            ag = rt.agents[rt.orchestrator]
            ag.cfg.telegram_token = token
            ag.cfg.allowed_chat_ids = allowed_ids
            import yaml
            cfg_path = ag.cfg.dir / "config.yaml"
            if cfg_path.exists():
                ydata = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
                if "telegram" not in ydata or not isinstance(ydata["telegram"], dict):
                    ydata["telegram"] = {}
                ydata["telegram"]["token"] = "${TELEGRAM_TOKEN_NATA}"
                ydata["telegram"]["allowed_chat_ids"] = "${TELEGRAM_ALLOWED_IDS}"
                cfg_path.write_text(yaml.safe_dump(ydata, sort_keys=False, allow_unicode=True), encoding="utf-8")

        # Reload bot proses
        from channels.telegram_bot import reload_telegram, stop_telegram
        if token:
            try:
                reload_telegram(rt)
            except Exception as e:
                return JSONResponse({"ok": True, "warning": f"Pengaturan disimpan ke .env, namun bot gagal dimulai: {e}"})
        else:
            stop_telegram(rt)

        return {"ok": True, "message": f"Pengaturan Telegram multi-user berhasil disimpan ({len(allowed_ids)} pengguna terdaftar)."}

    @app.post("/api/settings/telegram/test")
    async def api_settings_telegram_test(request: Request):
        guard(request)
        data = await request.json()
        token = (data.get("token") or "").strip() or (rt.agents[rt.orchestrator].cfg.telegram_token if rt.orchestrator in rt.agents else "") or os.environ.get("TELEGRAM_TOKEN_NATA", "")
        owner_raw = str(data.get("owner_chat_id") or "").strip()
        coworkers_raw = str(data.get("coworker_chat_ids") or "").strip()

        import re
        owner_id = int(owner_raw) if owner_raw.lstrip("-").isdigit() else None
        coworker_ids = [int(x) for x in re.split(r"[,\s]+", coworkers_raw) if x.lstrip("-").isdigit()]
        target_ids = ([owner_id] if owner_id else []) + [x for x in coworker_ids if x != owner_id]

        if not target_ids and rt.orchestrator in rt.agents:
            target_ids = rt.agents[rt.orchestrator].cfg.allowed_chat_ids

        if not token:
            return JSONResponse({"error": "Bot Token belum diisi."}, status_code=400)
        if not target_ids:
            return JSONResponse({"error": "Chat ID belum diisi. Masukkan setidaknya Owner Chat ID akun Anda."}, status_code=400)

        import httpx
        errs = []
        sent_count = 0
        async with httpx.AsyncClient(timeout=10.0) as client:
            for cid in target_ids:
                is_o = (cid == owner_id)
                msg = ("👑 *Tes Koneksi AI Office (Owner Access)*\n\n"
                       "Halo Owner! Bot Telegram Ming terhubung dengan akses penuh ke sistem AI Office.") if is_o else (
                       "👋 *Tes Koneksi AI Office (Team Member)*\n\n"
                       "Halo! Akun Telegram Anda telah terdaftar sebagai rekan tim. Anda dapat langsung menugaskan tugas ke Ming di chat ini.")
                try:
                    resp = await client.post(
                        f"https://api.telegram.org/bot{token}/sendMessage",
                        json={"chat_id": cid, "text": msg, "parse_mode": "Markdown"}
                    )
                    rjson = resp.json()
                    if rjson.get("ok"):
                        sent_count += 1
                    else:
                        errs.append(f"Chat ID {cid}: {rjson.get('description')}")
                except Exception as e:
                    errs.append(f"Chat ID {cid}: {e}")

        if sent_count > 0:
            return {"ok": True, "message": f"Pesan uji coba berhasil terkirim ke {sent_count} akun Telegram!" + (f" (Catatan kendala: {'; '.join(errs)})" if errs else "")}
        return JSONResponse({"error": f"Gagal mengirim pesan: {'; '.join(errs)}"}, status_code=400)
    @app.post("/api/telegram/webhook")
    async def telegram_webhook(request: Request):
        try:
            update = await request.json()
            bots = getattr(rt, "telegram_bots", {})
            orch_bot = bots.get(rt.orchestrator) or (next(iter(bots.values())) if bots else None)
            if orch_bot:
                orch_bot._safe_handle(update)
            return {"ok": True}
        except Exception as e:
            return JSONResponse({"ok": False, "error": str(e)}, status_code=500)

    return app
