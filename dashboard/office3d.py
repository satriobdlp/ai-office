"""Kantor Virtual 3D isometrik (Three.js, aset dibuat dari bentuk dasar: tanpa model/gambar eksternal)
dan tampilan cadangan 'Papan' tanpa WebGL. Keduanya memakai aliran SSE yang sama (/office/stream).

Privasi: seluruh teks yang tampil berasal dari stream yang SUDAH disaring di server (mode tim = teks publik saja).
Semua teks dari stream dipasang lewat textContent, tidak pernah innerHTML.
"""
from __future__ import annotations

import json

from core import org
from .nav import SIDEBAR_CSS, SIDEBAR_JS, render_sidebar

OFFICE_DATA = {
    "divs": {k: {"name": v["name"], "tag": v["tag"], "color": v["color"]} for k, v in org.DIVISIONS.items()},
    "layout": org.OFFICE_LAYOUT,
}


def render(template: str, mode: str, token: str, office_url: str, board_url: str) -> str:
    owner = mode == "owner"
    return (template.replace("__MODE__", mode).replace("__TOKEN__", token)
            .replace("__OFFICEURL__", office_url).replace("__BOARDURL__", board_url)
            .replace("__MODELABEL__", "mode lihat-saja" if mode == "viewer" else "pemilik")
            .replace("__OWNERDISPLAY__", "inline-flex" if owner else "none")
            .replace("__DIVS__", json.dumps(OFFICE_DATA["divs"])).replace("__LAYOUT__", json.dumps(OFFICE_DATA["layout"])))
COMMON_CSS = r"""
<style>
main{max-width:1480px!important}
#top{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-bottom:12px}#top h1{margin:0 8px 0 0}
#top .sp{margin-left:auto;display:flex;gap:12px}
#wrap{display:grid;grid-template-columns:minmax(0,1fr) 320px;gap:16px;align-items:start}
@media(max-width:900px){#wrap{grid-template-columns:1fr}}
.fi{display:flex;gap:8px;padding:5px 0;border-bottom:1px solid var(--bd);font-size:12.5px}.fi .t{color:var(--mut);white-space:nowrap}
.dot{width:9px;height:9px;border-radius:50%;margin-top:5px;flex:none}
#feed{max-height:360px;overflow:auto}
.cs{display:flex;gap:8px;align-items:center;padding:4px 0;font-size:12.5px;border-bottom:1px solid var(--bd)}
.cs b{font-family:ui-monospace,monospace}.chip{padding:1px 7px;border-radius:99px;color:#fff;font-size:11px;white-space:nowrap}
aside h2{font-size:15px;margin:16px 0 8px}
</style>
"""

# ---------------------------------------------------------------- 3D (HQ)
HQ_HTML = r"""<!doctype html><html lang="id"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Kantor Virtual HQ</title><link rel="stylesheet" href="/static/office.css?v=suite32">
<style>__SIDEBAR_CSS__</style>
</head><body>
<div class="mc-shell">
 __SIDEBAR__
 <div class="mc-main mc-office-main">
  <div id="hq">
   <div id="head">
    <div id="title" class="card">__BACK__<div><b>Kantor Virtual HQ</b><small id="modelabel">__ORG__</small></div><span id="live" class="live">menyambung…</span>__VIEWBADGE__</div>
    <div id="tiles">
     <div class="tile card"><small>WIB</small><b id="s-wib">--.--.--</b></div>
     <div class="tile card"><small>Token keluar</small><b id="s-out">-</b></div>
     <div class="tile card"><small>Token diproses</small><b id="s-in">-</b></div>
     <div class="tile card"><small id="s-meet-l">Rapat berikutnya</small><b id="s-meet">-</b></div>
     <div class="tile card"><small>Aksi</small><b id="s-act">-</b></div>
     <div class="tile card"><small>Sesi aktif</small><b id="s-ses">-</b></div>
     __RAMTILE__
    </div>
   </div>
   <aside id="left" class="card"><h3>Aktivitas langsung</h3><div id="chips"></div><div id="feed"></div></aside>
   <section id="stagewrap" class="card">
    <div id="stage"><canvas id="gl"></canvas><div id="ov"><div id="tip"><span id="tiptext"></span></div></div></div>
    <div id="hudtop" class="hud"><div class="seg"><button data-light="auto" title="Otomatis (ikut jam WIB)">🕒<span class="t"> Otomatis</span></button><button data-light="light" title="Terang">☀️<span class="t"> Terang</span></button><button data-light="dark" title="Gelap">🌙<span class="t"> Gelap</span></button></div>
     <button class="hbtn" id="home" title="Sudut awal">↺<span class="t"> Sudut awal</span></button><button class="hbtn" id="full" title="Layar penuh (F)">⤢<span class="t"> Layar penuh</span></button></div>

    <div id="detail" class="card" hidden></div>
    <div id="nogl" hidden><div>Peramban ini tidak mendukung WebGL.<br><a href="__BOARDURL__">Buka tampilan papan (ringan)</a></div></div>

    <!-- Floating Command Bar -->
    <div id="cmdbar" class="mc-cmdbar">
      <div class="mc-mode-toggle" id="mode-toggle">
        <button type="button" class="mc-mode-btn on" data-mode="plan" id="btn-mode-plan" title="Plan Mode: Refine task and draft execution plan without delegating">📋 Plan</button>
        <button type="button" class="mc-mode-btn" data-mode="build" id="btn-mode-build" title="Build Mode: Delegate tasks to agents and execute">🔨 Build</button>
      </div>
      <div class="mc-target-wrap">
        <select id="cmd-target" class="mc-target-select" title="Target Agent">
          <option value="" selected>Office Standby (0 agents)</option>
        </select>
      </div>
      <div class="mc-input-wrap">
        <input type="text" id="cmd-input" class="mc-cmd-input" placeholder="Type instruction or discuss plan... (Press Enter)" autocomplete="off">
        <button type="button" id="cmd-send" class="mc-cmd-send" title="Send Task (Enter)">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
            <line x1="22" y1="2" x2="11" y2="13"></line>
            <polygon points="22 2 15 22 11 13 2 9 22 2"></polygon>
          </svg>
        </button>
      </div>
      <button type="button" id="cmd-drawer-toggle" class="mc-drawer-btn" title="Open Conversation &amp; Delegation Drawer">
        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"></path>
        </svg>
        <span class="mc-badge-dot" id="drawer-unread" style="display:none"></span>
      </button>
    </div>

    <!-- Slide-Out Chat & Delegation Drawer -->
    <div id="chat-drawer" class="mc-drawer">
      <div class="mc-drawer-header">
        <div class="mc-drawer-title">
          <div class="mc-drawer-avatar" id="drawer-avatar">🪑</div>
          <div>
            <b id="drawer-agent-name">Office Standby</b>
            <small id="drawer-agent-role">No agents active</small>
          </div>
        </div>
        <div class="mc-drawer-actions">
          <button type="button" class="mc-btn-reset-chat" id="drawer-reset-btn" title="Clear Conversation">Clear</button>
          <button type="button" class="mc-drawer-close" id="drawer-close-btn" title="Close">✕</button>
        </div>
      </div>
      <div class="mc-drawer-mode-indicator" id="drawer-mode-indicator">
        <span class="mc-mode-badge plan" id="drawer-mode-badge">Mode: PLAN (Discussion &amp; Strategy)</span>
      </div>
      <div class="mc-drawer-body" id="drawer-log">
        <div class="mc-chat-empty">No messages yet. Send a task to get started.</div>
      </div>
      <div class="mc-drawer-footer">
        <div class="mc-drawer-input-row">
          <textarea id="drawer-input" class="mc-drawer-input" placeholder="Type instructions... (Enter to send, Shift+Enter for newline)" rows="2"></textarea>
          <button type="button" id="drawer-send-btn" class="mc-drawer-send">Send</button>
        </div>
      </div>
    </div>
   </section>
   <aside id="right" class="card"><div class="tabs"><button class="tab on" data-tab="backlog">Backlog<span id="n-backlog">0</span></button><button class="tab" data-tab="cron">Cron<span id="n-cron">0</span></button>
    <a href="__BOARDURL__" style="margin-left:auto;font-size:12px;align-self:center">Papan ringan</a></div><div id="side"></div></aside>
   <div id="cards"></div>

  </div>
 </div>
</div>
__SIDEBAR_JS__
<script>window.OFFICE_CFG=__CFG__;</script>
<script src="/static/three.min.js"></script><script src="/static/office.js?v=suite32"></script>
</body></html>"""


def render_hq(mode: str, token: str, board_url: str, team_link: str = "", org_name: str = "GoodCircle", current_path: str = "/office", initial_agents: list = None) -> str:
    cfg = {"mode": mode, "token": token, "divs": OFFICE_DATA["divs"], "layout": OFFICE_DATA["layout"], "tz": "Asia/Jakarta", "org": org_name, "initial_agents": initial_agents or []}
    owner = mode == "owner"
    sb = render_sidebar(current_path=current_path, mode=mode, token=token)
    return (HQ_HTML.replace("__CFG__", json.dumps(cfg).replace("<", "\\u003c"))
            .replace("__SIDEBAR__", sb)
            .replace("__SIDEBAR_CSS__", SIDEBAR_CSS)
            .replace("__SIDEBAR_JS__", SIDEBAR_JS)
            .replace("__VIEWBADGE__", "" if owner else '<span class="live">mode lihat-saja</span>')
            .replace("__BACK__", '<a class="back" href="/" title="Kembali">←</a>' if owner else "")
            .replace("__RAMTILE__", '<div class="tile card"><small>RAM box</small><b id="s-ram">-</b></div>' if owner else "")
            .replace("__BOARDURL__", board_url).replace("__ORG__", org_name)
            .replace("__TEAMLINK__", ""))


BOARD_HTML = COMMON_CSS + r"""
<style>
/* Team strip */
#team-strip{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:10px;margin-bottom:14px}
.tm-card{background:var(--card);border:1px solid var(--bd);border-radius:12px;padding:10px 13px;display:flex;flex-direction:column;gap:5px;position:relative;transition:border-color .15s}
.tm-card:hover{border-color:var(--ac)}
.tm-head{display:flex;align-items:center;gap:8px}
.tm-avatar{width:26px;height:26px;border-radius:50%;display:flex;align-items:center;justify-content:center;font-weight:700;font-size:12px;color:#fff;flex-shrink:0}
.tm-title{font-weight:600;font-size:13px;line-height:1.2}
.tm-role{font-size:11px;color:var(--mut)}
.tm-dot{width:8px;height:8px;border-radius:50%;margin-left:auto;flex-shrink:0;background:#56616b}
.tm-status{font-size:11.5px;color:var(--mut);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.tm-badge{font-size:10px;padding:2px 7px;border-radius:4px;background:var(--stagebg);color:var(--mut);align-self:flex-start}

/* Layout override: widen right-hand panel for sleek vertical task list */
#wrap{display:grid;grid-template-columns:minmax(0,1fr) 380px;gap:18px;align-items:start}
@media(max-width:1080px){#wrap{grid-template-columns:1fr}}

/* Calendar Hub */
.cal-box{background:var(--card);border:1px solid var(--bd);border-radius:16px;overflow:hidden;box-shadow:0 4px 20px rgba(0,0,0,0.05)}
.cal-topbar{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:12px;padding:14px 18px;border-bottom:1px solid var(--bd);background:var(--card)}
.cal-nav-group{display:flex;align-items:center;gap:8px}
.cal-month-title{margin:0;font-size:17px;font-weight:700;min-width:160px;letter-spacing:-0.2px}
.cal-btn{background:var(--stagebg);border:1px solid var(--bd);border-radius:8px;padding:6px 12px;font-size:12px;font-weight:500;color:var(--fg);cursor:pointer;transition:all .15s}
.cal-btn:hover{background:var(--bd)}
.cal-btn.primary{background:var(--ac);border-color:var(--ac);color:#fff;font-weight:600}
.cal-btn.primary:hover{opacity:.9}
.btn-cal-act{background:var(--ac);color:#fff;border:1px solid var(--ac);border-radius:8px;padding:6px 14px;font-size:12.5px;font-weight:600;cursor:pointer;transition:opacity .15s}
.btn-cal-act:hover{opacity:.9}
.btn-cal-sec{background:var(--card);color:var(--fg);border:1px solid var(--bd);border-radius:8px;padding:6px 14px;font-size:12.5px;font-weight:500;text-decoration:none;display:inline-flex;align-items:center;transition:background .15s}
.btn-cal-sec:hover{background:var(--stagebg)}

.cal-views{display:inline-flex;border:1px solid var(--bd);border-radius:8px;overflow:hidden}
.cal-vbtn{background:var(--stagebg);border:none;padding:6px 12px;font-size:12px;font-weight:500;color:var(--mut);cursor:pointer;border-right:1px solid var(--bd)}
.cal-vbtn:last-child{border-right:none}
.cal-vbtn.active{background:var(--card);color:var(--fg);font-weight:600;box-shadow:inset 0 2px 0 var(--ac)}

/* Filter Pills */
.cal-filter-bar{display:flex;align-items:center;gap:6px;flex-wrap:wrap;padding:10px 18px;border-bottom:1px solid var(--bd);background:var(--stagebg);font-size:12px}
.cal-fpill{display:inline-flex;align-items:center;gap:5px;padding:3px 10px;border-radius:99px;border:1px solid var(--bd);background:var(--card);color:var(--mut);cursor:pointer;user-select:none;font-size:11.5px;transition:all .15s}
.cal-fpill:hover{border-color:var(--ac);color:var(--fg)}
.cal-fpill.active{background:var(--fg);color:var(--bg);border-color:var(--fg);font-weight:600}
.cal-fdot{width:7px;height:7px;border-radius:50%}

/* Month Grid - Sleek Card Grid per Reference */
.cal-grid-header{display:grid;grid-template-columns:repeat(7,1fr);gap:10px;padding:14px 18px 8px;font-size:11px;font-weight:700;color:var(--mut);letter-spacing:0.8px;text-align:left}
.cal-grid-header>div{padding-left:6px}
.cal-grid-body{display:grid;grid-template-columns:repeat(7,1fr);gap:10px;padding:0 18px 18px;background:transparent}

.cal-day{border-radius:14px;min-height:88px;padding:10px 12px;display:flex;flex-direction:column;justify-content:space-between;cursor:pointer;transition:transform .15s ease,box-shadow .15s ease,border-color .15s ease;user-select:none;position:relative;background:var(--card);border:1px solid var(--bd)}
.cal-day:hover{transform:translateY(-2px);box-shadow:0 6px 16px rgba(0,0,0,0.06)}
.cal-day-num{font-size:14.5px;font-weight:700;line-height:1}

/* Empty days (no tasks) */
.cal-day.empty{background:var(--stagebg);border-color:var(--bd);opacity:0.6}
.cal-day.empty .cal-day-num{color:var(--mut)}
.cal-day.empty:hover{opacity:0.95;border-color:var(--ac)}

/* Other month */
.cal-day.other-month{background:transparent;border:1px dashed var(--bd);opacity:0.3;cursor:default}
.cal-day.other-month:hover{transform:none;box-shadow:none}

/* Days with tasks: Soft Pastel Palettes */
.cal-day.has-tasks.pastel-blue{background:#eff6ff;border-color:#bfdbfe;color:#1d4ed8}
.cal-day.has-tasks.pastel-yellow{background:#fefce8;border-color:#fef08a;color:#b45309}
.cal-day.has-tasks.pastel-green{background:#f0fdf4;border-color:#bbf7d0;color:#15803d}
.cal-day.has-tasks.pastel-coral{background:#fff1f2;border-color:#fecdd3;color:#be123c}
.cal-day.has-tasks.pastel-purple{background:#faf5ff;border-color:#e9d5ff;color:#7e22ce}

/* Dark mode adjustments for pastel cards */
@media (prefers-color-scheme: dark) {
  :root:not([data-theme=light]) .cal-day.empty{background:rgba(255,255,255,0.02)}
  :root:not([data-theme=light]) .cal-day.has-tasks.pastel-blue{background:rgba(37,99,235,0.16);border-color:rgba(59,130,246,0.38);color:#93c5fd}
  :root:not([data-theme=light]) .cal-day.has-tasks.pastel-yellow{background:rgba(217,119,6,0.16);border-color:rgba(245,158,11,0.38);color:#fde68a}
  :root:not([data-theme=light]) .cal-day.has-tasks.pastel-green{background:rgba(22,163,74,0.16);border-color:rgba(34,197,94,0.38);color:#86efac}
  :root:not([data-theme=light]) .cal-day.has-tasks.pastel-coral{background:rgba(225,29,72,0.16);border-color:rgba(244,63,94,0.38);color:#fda4af}
  :root:not([data-theme=light]) .cal-day.has-tasks.pastel-purple{background:rgba(126,34,206,0.16);border-color:rgba(168,85,247,0.38);color:#d8b4fe}
}

/* Task count pill at bottom of day card */
.day-tasks-badge{font-size:11.5px;font-weight:600;line-height:1.2}

/* Active / Selected Day */
.cal-day.selected{outline:2.5px solid var(--ac);outline-offset:-2px;box-shadow:0 0 0 4px rgba(37,99,235,0.16),0 8px 20px rgba(0,0,0,0.1);transform:translateY(-2px);z-index:2}
.cal-day.today::after{content:'';position:absolute;top:10px;right:10px;width:7px;height:7px;border-radius:50%;background:var(--ac)}

/* Agenda View */
.cal-agenda-wrap{display:none;padding:14px 18px;flex-direction:column;gap:10px}
.agenda-card{background:var(--stagebg);border:1px solid var(--bd);border-radius:10px;padding:12px 15px;display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;border-left:4px solid var(--ac)}
.agenda-info{display:flex;flex-direction:column;gap:3px;min-width:220px;flex:1}
.agenda-title-row{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.agenda-title{font-weight:600;font-size:13.5px;color:var(--fg)}
.agenda-cron{font-family:ui-monospace,monospace;font-size:11px;background:var(--card);padding:2px 6px;border-radius:4px;border:1px solid var(--bd);color:var(--mut)}
.agenda-prompt{font-size:12px;color:var(--mut);line-height:1.35}
.agenda-actions{display:flex;align-items:center;gap:8px}

/* Right Side Panel & Vertical Task List (Matching Mockup) */
#board-aside{background:var(--card);border:1px solid var(--bd);border-radius:16px;overflow:hidden;box-shadow:0 4px 20px rgba(0,0,0,0.05);display:flex;flex-direction:column}
.aside-tabs{display:flex;background:var(--stagebg);border-bottom:1px solid var(--bd);padding:5px;gap:5px}
.aside-tab{flex:1;background:transparent;border:none;border-radius:8px;padding:8px 6px;font-size:11.5px;font-weight:600;color:var(--mut);cursor:pointer;transition:all .15s;display:flex;align-items:center;justify-content:center;gap:5px}
.aside-tab:hover{color:var(--fg)}
.aside-tab.on{background:var(--card);color:var(--fg);box-shadow:0 2px 6px rgba(0,0,0,0.08)}
.aside-badge{font-size:10px;background:var(--stagebg);border:1px solid var(--bd);border-radius:99px;padding:1px 6px;color:var(--mut)}

.aside-view-content{display:flex;flex-direction:column}
.sel-date-header{padding:18px 20px 14px;border-bottom:1px solid var(--bd);background:linear-gradient(to bottom,var(--card),var(--stagebg))}
.sel-date-label{font-size:10.5px;font-weight:700;color:var(--mut);letter-spacing:0.8px;margin-bottom:4px}
.sel-date-title{font-size:16px;font-weight:800;color:var(--fg);letter-spacing:-0.2px;text-transform:uppercase}
.sel-date-sub{font-size:12px;color:var(--mut);margin-top:3px}

.sel-tasks-list{padding:14px;display:flex;flex-direction:column;gap:10px;max-height:560px;overflow-y:auto}

.task-item-card{display:flex;align-items:center;gap:12px;padding:12px 14px;border-radius:12px;background:var(--card);border:1px solid var(--bd);cursor:pointer;transition:all .15s ease;position:relative}
.task-item-card:hover{border-color:var(--ac);background:var(--stagebg);transform:translateX(2px);box-shadow:0 4px 14px rgba(0,0,0,0.06)}
.task-icon-box{width:42px;height:42px;border-radius:12px;display:flex;align-items:center;justify-content:center;flex-shrink:0;transition:transform .15s ease}
.task-item-card:hover .task-icon-box{transform:scale(1.05)}
.task-content{flex:1;min-width:0;display:flex;flex-direction:column;gap:3px}
.task-title{font-size:13.5px;font-weight:600;color:var(--fg);line-height:1.35;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.task-meta{font-size:11.5px;color:var(--mut);display:flex;align-items:center;gap:6px}
.task-agent-tag{font-size:10.5px;font-weight:600;padding:1px 6px;border-radius:4px}
.task-act-arrow{font-size:14px;color:var(--mut);opacity:0.4;transition:all .15s;padding-left:4px}
.task-item-card:hover .task-act-arrow{opacity:1;color:var(--ac);transform:translateX(2px)}

/* Empty state */
.tasks-empty-state{padding:40px 20px;text-align:center;display:flex;flex-direction:column;align-items:center;gap:8px;color:var(--mut)}
.tasks-empty-icon{width:48px;height:48px;border-radius:50%;background:var(--stagebg);border:1px solid var(--bd);display:flex;align-items:center;justify-content:center;font-size:22px;margin-bottom:4px}
.tasks-empty-title{font-size:14px;font-weight:600;color:var(--fg)}
.tasks-empty-desc{font-size:12px;color:var(--mut);max-width:240px;line-height:1.4}

/* Modal */
.cal-modal-backdrop{position:fixed;inset:0;background:rgba(0,0,0,0.65);backdrop-filter:blur(4px);z-index:1000;display:none;align-items:center;justify-content:center;padding:16px}
.cal-modal-box{background:var(--card);border:1px solid var(--bd);border-radius:16px;max-width:520px;width:100%;box-shadow:0 12px 30px rgba(0,0,0,0.35);overflow:hidden;animation:popIn .15s ease-out}
@keyframes popIn{from{transform:scale(0.96);opacity:0}to{transform:scale(1);opacity:1}}
.cal-modal-header{display:flex;align-items:center;justify-content:space-between;padding:14px 18px;border-bottom:1px solid var(--bd);background:var(--stagebg)}
.cal-modal-header h3{margin:0;font-size:15px;font-weight:600}
.cal-modal-close{background:none;border:none;font-size:18px;color:var(--mut);cursor:pointer;padding:0 4px}
.cal-modal-close:hover{color:var(--fg)}
.cal-modal-body{padding:16px 18px;display:flex;flex-direction:column;gap:12px;font-size:13px}
.cal-modal-row{display:flex;flex-direction:column;gap:3px}
.cal-modal-row label{font-size:10.5px;font-weight:600;text-transform:uppercase;letter-spacing:0.5px;color:var(--mut)}
.cal-modal-row span.val{font-size:13px;font-weight:500}
.cal-modal-footer{padding:12px 18px;border-top:1px solid var(--bd);background:var(--stagebg);display:flex;justify-content:flex-end;gap:8px}

/* Toast */
#cal-toast{position:fixed;bottom:24px;right:24px;z-index:1100;background:#0f172a;color:#fff;border:1px solid #334155;border-radius:8px;padding:9px 15px;font-size:12.5px;box-shadow:0 8px 20px rgba(0,0,0,0.3);display:none;align-items:center;gap:8px}
.cron-preset{font-size:11px;padding:2px 7px;border-radius:4px;background:var(--stagebg);border:1px solid var(--bd);cursor:pointer;color:var(--mut);user-select:none}
.cron-preset:hover{border-color:var(--ac);color:var(--ac)}
</style>

<div id="top">
  <h1>Kantor Virtual · Papan Operasional &amp; Kalender</h1>
  <span id="conn" class="badge">menyambung…</span>
  <span id="mode" class="badge">__MODELABEL__</span>
  <span id="stats" class="mut"></span>
  <span class="sp">
    <button id="btn-open-add" class="btn-cal-act" style="display:__OWNERDISPLAY__" onclick="openAddModal()">+ Jadwal Baru</button>
    <a href="__OFFICEURL__" class="btn-cal-sec">Tampilan 3D</a>
  </span>
</div>

<div id="wrap">
  <div id="board-main">
    <!-- Team Strip Cards -->
    <div id="team-strip"></div>

    <!-- Calendar Hub Card -->
    <div class="cal-box">
      <!-- Toolbar -->
      <div class="cal-topbar">
        <div class="cal-nav-group">
          <button class="cal-btn" onclick="prevMonth()" title="Bulan Sebelumnya">‹</button>
          <button class="cal-btn" onclick="goToday()">Hari Ini</button>
          <button class="cal-btn" onclick="nextMonth()" title="Bulan Berikutnya">›</button>
          <h2 id="cal-month-title" class="cal-month-title">Oktober 2026</h2>
        </div>
        <div style="display:flex;align-items:center;gap:10px;">
          <div class="cal-views">
            <button id="btn-v-month" class="cal-vbtn active" onclick="switchView('month')">📅 Bulan</button>
            <button id="btn-v-agenda" class="cal-vbtn" onclick="switchView('agenda')">📋 Agenda</button>
          </div>
          <span id="cal-total-badge" class="badge" style="font-size:11px;background:var(--stagebg);color:var(--mut)">0 Rutinitas</span>
        </div>
      </div>

      <!-- Filter Pills -->
      <div class="cal-filter-bar" id="filter-pills">
        <span class="mut" style="font-size:11px;font-weight:600;margin-right:4px;">FILTER:</span>
        <div class="cal-fpill active" data-agent="all" onclick="setFilter('all')">Semua</div>
        <div class="cal-fpill" data-agent="ming" onclick="setFilter('ming')"><span class="cal-fdot" style="background:#ea580c"></span>Ming</div>
        <div class="cal-fpill" data-agent="hao" onclick="setFilter('hao')"><span class="cal-fdot" style="background:#2563eb"></span>Hao</div>
        <div class="cal-fpill" data-agent="kai" onclick="setFilter('kai')"><span class="cal-fdot" style="background:#06b6d4"></span>Kai</div>
        <div class="cal-fpill" data-agent="jun" onclick="setFilter('jun')"><span class="cal-fdot" style="background:#10b981"></span>Jun</div>
        <div class="cal-fpill" data-agent="feng" onclick="setFilter('feng')"><span class="cal-fdot" style="background:#8b5cf6"></span>Feng</div>
        <div class="cal-fpill" data-agent="lin" onclick="setFilter('lin')"><span class="cal-fdot" style="background:#10b981"></span>Lin</div>
        <div class="cal-fpill" data-agent="meeting" onclick="setFilter('meeting')"><span class="cal-fdot" style="background:#f59e0b"></span>Rapat Tim</div>
      </div>

      <!-- Month Grid View -->
      <div id="cal-month-view">
        <div class="cal-grid-header">
          <div>SEN</div><div>SEL</div><div>RAB</div><div>KAM</div><div>JUM</div><div>SAB</div><div>MIN</div>
        </div>
        <div class="cal-grid-body" id="cal-grid"></div>
      </div>

      <!-- Agenda List View -->
      <div id="cal-agenda-view" class="cal-agenda-wrap"></div>
    </div>
  </div>

  <aside id="board-aside">
    <div class="aside-tabs">
      <button id="tab-btn-tasks" class="aside-tab on" onclick="switchAsideTab('tasks')">📅 Jadwal Tanggal</button>
      <button id="tab-btn-cases" class="aside-tab" onclick="switchAsideTab('cases')">📁 Case <span id="n-cases" class="aside-badge">0</span></button>
      <button id="tab-btn-feed" class="aside-tab" onclick="switchAsideTab('feed')">⚡ Aktivitas</button>
    </div>

    <!-- Tab 1: Selected Day Tasks -->
    <div id="aside-view-tasks" class="aside-view-content">
      <div class="sel-date-header">
        <div class="sel-date-label">AGENDA &amp; TUGAS TANGGAL</div>
        <div id="sel-date-title" class="sel-date-title">-</div>
        <div id="sel-date-sub" class="sel-date-sub">0 rutinitas terjadwal</div>
      </div>
      <div id="sel-tasks-list" class="sel-tasks-list"></div>
    </div>

    <!-- Tab 2: Cases -->
    <div id="aside-view-cases" class="aside-view-content" style="display:none">
      <div style="padding:16px 18px 8px;font-size:12px;font-weight:700;color:var(--mut);letter-spacing:0.5px;">KASUS AKTIF</div>
      <div id="cases" style="padding:0 18px 18px;">Belum ada case.</div>
    </div>

    <!-- Tab 3: Activity Feed -->
    <div id="aside-view-feed" class="aside-view-content" style="display:none">
      <div style="padding:16px 18px 8px;font-size:12px;font-weight:700;color:var(--mut);letter-spacing:0.5px;">LOG AKTIVITAS LANGSUNG</div>
      <div id="feed" style="padding:0 18px 18px;max-height:560px;overflow-y:auto;"></div>
    </div>
  </aside>
</div>

<!-- Modal Detail Rutinitas -->
<div id="modal-detail" class="cal-modal-backdrop" onclick="if(event.target===this)closeDetailModal()">
  <div class="cal-modal-box">
    <div class="cal-modal-header">
      <h3 id="md-title">Detail Rutinitas</h3>
      <button class="cal-modal-close" onclick="closeDetailModal()">✕</button>
    </div>
    <div class="cal-modal-body">
      <div style="display:flex;align-items:center;gap:10px;padding-bottom:8px;border-bottom:1px solid var(--bd);">
        <span id="md-avatar" class="tm-avatar" style="background:#2563eb">H</span>
        <div>
          <div id="md-agent-name" style="font-weight:600;font-size:14px;">Hao</div>
          <div id="md-job-type" class="mut" style="font-size:11.5px;">Rutinitas Agen Terjadwal</div>
        </div>
        <span id="md-cron-chip" class="agenda-cron" style="margin-left:auto;">0 9 * * 1-5</span>
      </div>
      <div class="cal-modal-row">
        <label>Jadwal Rutin</label>
        <span id="md-schedule-desc" class="val">-</span>
      </div>
      <div class="cal-modal-row">
        <label>Waktu Eksekusi Berikutnya</label>
        <span id="md-next-run" class="val" style="color:var(--ac);font-weight:600;">-</span>
      </div>
      <div class="cal-modal-row">
        <label>Instruksi / Prompt Otomatis</label>
        <pre id="md-prompt" style="background:var(--stagebg);padding:10px;border-radius:6px;font-size:12px;white-space:pre-wrap;max-height:160px;overflow-y:auto;border:1px solid var(--bd);margin:0;font-family:inherit;line-height:1.45;"></pre>
      </div>
    </div>
    <div class="cal-modal-footer">
      <button class="cal-btn" onclick="closeDetailModal()">Tutup</button>
      <button id="btn-run-job" class="cal-btn primary" style="display:__OWNERDISPLAY__" onclick="triggerCurrentJob()">⚡ Jalankan Sekarang</button>
    </div>
  </div>
</div>

<!-- Modal Tambah Rutinitas -->
<div id="modal-add" class="cal-modal-backdrop" onclick="if(event.target===this)closeAddModal()">
  <div class="cal-modal-box">
    <div class="cal-modal-header">
      <h3>+ Tambah Jadwal Rutinitas Baru</h3>
      <button class="cal-modal-close" onclick="closeAddModal()">✕</button>
    </div>
    <div class="cal-modal-body">
      <div class="cal-modal-row">
        <label>Agen Penanggung Jawab</label>
        <select id="add-agent" style="padding:7px 10px;border-radius:6px;border:1px solid var(--bd);background:var(--stagebg);color:var(--fg);font:inherit;">
          <option value="ming">Ming (Creative Orchestrator)</option>
          <option value="hao">Hao (Head of Content Strategy)</option>
          <option value="kai">Kai (Master Copywriter &amp; Hook Specialist)</option>
          <option value="jun">Jun (Editorial Content Planner)</option>
          <option value="feng">Feng (Social Media Data Analyst)</option>
          <option value="lin">Lin (Client Relations &amp; WhatsApp CRM Specialist)</option>
        </select>
      </div>
      <div class="cal-modal-row">
        <label>Nama Pengenal Rutinitas</label>
        <input id="add-name" type="text" placeholder="misal: audit_konten_mingguan" style="padding:7px 10px;border-radius:6px;border:1px solid var(--bd);background:var(--stagebg);color:var(--fg);font:inherit;" />
      </div>
      <div class="cal-modal-row">
        <label>Ekspresi Cron (5 Bagian)</label>
        <input id="add-cron" type="text" placeholder="0 9 * * 1-5" style="padding:7px 10px;border-radius:6px;border:1px solid var(--bd);background:var(--stagebg);color:var(--fg);font-family:ui-monospace,monospace;" />
        <div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:4px;">
          <span class="cron-preset" onclick="fillCron('0 9 * * 1-5')">Sen-Jum 09:00</span>
          <span class="cron-preset" onclick="fillCron('30 8 * * 1,3,5')">Sen,Rab,Jum 08:30</span>
          <span class="cron-preset" onclick="fillCron('0 16 * * 5')">Jumat 16:00</span>
          <span class="cron-preset" onclick="fillCron('0 10 * * 1-5')">Sen-Jum 10:00</span>
        </div>
      </div>
      <div class="cal-modal-row">
        <label>Prompt / Instruksi Agen</label>
        <textarea id="add-prompt" rows="3" placeholder="Instruksi spesifik yang harus dikerjakan agen saat jadwal ini aktif..." style="padding:7px 10px;border-radius:6px;border:1px solid var(--bd);background:var(--stagebg);color:var(--fg);font:inherit;resize:vertical;"></textarea>
      </div>
      <div id="add-error" style="color:var(--bad);font-size:12px;display:none;"></div>
    </div>
    <div class="cal-modal-footer">
      <button class="cal-btn" onclick="closeAddModal()">Batal</button>
      <button id="btn-submit-add" class="cal-btn primary" onclick="submitAddJob()">Simpan &amp; Jadwalkan</button>
    </div>
  </div>
</div>

<div id="cal-toast"></div>

<script>
"use strict";
const MODE = "__MODE__", TOKEN = "__TOKEN__", DIVS = __DIVS__, LAYOUT = __LAYOUT__;
const $ = id => document.getElementById(id);
const LED = {idle:'#56616b', thinking:'#3ec6ff', tool:'#3ec6ff', waiting_approval:'#ffc247', delegating:'#9aa8ff', chatting:'#5bd68a', error:'#ff4d4d'};
const CST = {INTAKE:'#8a8f98', DISCOVERY:'#3d85c6', STRATEGY_READY:'#b8860b', SOLUTION_READY:'#d9822b', BUILD_READY:'#238b8b', VALIDATED:'#3f9a52', PENDING_APPROVAL:'#c99a00', ACTIVE:'#1f9d55', MEASURING:'#7b5fc9', CLOSED:'#6b7280', BLOCKED:'#c0392b', REWORK:'#d35400', CANCELLED:'#6b7280', ROLLED_BACK:'#a93226'};
const MONTHS = ['Januari','Februari','Maret','April','Mei','Juni','Juli','Agustus','September','Oktober','November','Desember'];

let agents = [], cases = [], feed = [], jobs = [];
let viewDate = new Date();
let selectedDate = new Date();
let activeFilter = 'all';
let activeView = 'month';
let selectedJob = null;

function escapeHtml(str){
  if(!str) return '';
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function fmtT(ts){return new Date(ts*1000).toLocaleTimeString('id-ID',{hour:'2-digit',minute:'2-digit',second:'2-digit'})}
function fmtDate(ts){
  if (!ts) return '-';
  const d = new Date(ts * 1000);
  return d.toLocaleDateString('id-ID', {weekday:'long', day:'numeric', month:'short', year:'numeric'}) + ' ' + d.toLocaleTimeString('id-ID', {hour:'2-digit', minute:'2-digit'}) + ' WIB';
}

function showToast(text, isError=false){
  const t = $('cal-toast');
  t.textContent = text;
  t.style.display = 'flex';
  t.style.borderColor = isError ? 'var(--bad)' : 'var(--ok)';
  clearTimeout(t._timer);
  t._timer = setTimeout(() => { t.style.display = 'none'; }, 4000);
}

function describeCron(cronStr){
  if(!cronStr) return '-';
  const p = cronStr.trim().split(/\s+/);
  if(p.length < 5) return cronStr;
  const [min, hr, dom, mon, dow] = p;
  const time = `${hr.padStart(2,'0')}:${min.padStart(2,'0')} WIB`;
  const dowMap = {'1-5':'Senin – Jumat','1,3,5':'Senin, Rabu, & Jumat','5':'Setiap Jumat','1':'Setiap Senin','*':'Setiap Hari','0,6':'Akhir Pekan'};
  const dDesc = dowMap[dow] || `Hari (dow: ${dow})`;
  return `${dDesc} pukul ${time}`;
}

function matchCronDate(cronStr, d){
  if(!cronStr || cronStr.startsWith('*/')) return false;
  const parts = cronStr.trim().split(/\s+/);
  if(parts.length < 5) return false;
  const [minP, hrP, domP, monP, dowP] = parts;
  const month = d.getMonth() + 1;
  const dom = d.getDate();
  const dow = d.getDay(); // 0=Sun, 1=Mon...6=Sat

  if(monP !== '*' && !matchPart(monP, month)) return false;
  if(domP !== '*' && !matchPart(domP, dom)) return false;
  if(dowP !== '*'){
    let matched = false;
    for(const s of dowP.split(',')){
      if(s === '*') { matched = true; break; }
      if(s.includes('-')){
        const [lo, hi] = s.split('-').map(Number);
        for(let x = lo; x <= hi; x++){
          const norm = (x === 7 ? 0 : x);
          if(norm === dow) { matched = true; break; }
        }
      } else {
        const norm = (Number(s) === 7 ? 0 : Number(s));
        if(norm === dow) { matched = true; break; }
      }
    }
    if(!matched) return false;
  }
  return true;
}

function matchPart(expr, val){
  for(const s of expr.split(',')){
    if(s === '*') return true;
    if(s.includes('-')){
      const [lo, hi] = s.split('-').map(Number);
      if(val >= lo && val <= hi) return true;
    } else if(s.includes('/')){
      const [, step] = s.split('/');
      const st = Number(step);
      if(st > 0 && val % st === 0) return true;
    } else {
      if(Number(s) === val) return true;
    }
  }
  return false;
}

function getCronTimeStr(cronStr){
  if(!cronStr) return '';
  const p = cronStr.trim().split(/\s+/);
  if(p.length < 2) return '';
  const min = p[0].padStart(2,'0');
  const hr = p[1].padStart(2,'0');
  if(hr === '*' || min.includes('*')) return '';
  return `${hr}:${min}`;
}

function formatTaskTitle(name){
  if(!name) return 'Tugas Rutinitas';
  const parts = name.split(/[·:\-]/);
  let title = parts.length > 1 ? parts.slice(1).join(' ').trim() : name.trim();
  if(title.includes('_')){
    title = title.split('_').map(w => w.charAt(0).toUpperCase() + w.slice(1)).join(' ');
  } else {
    title = title.charAt(0).toUpperCase() + title.slice(1);
  }
  return title;
}

function getPastelTheme(dateNum, dayJobs){
  if(!dayJobs || !dayJobs.length) return 'pastel-blue';
  if(dayJobs.some(j => j.type === 'meeting')) return 'pastel-yellow';
  const agents = new Set(dayJobs.map(j => j.agent).filter(Boolean));
  if(agents.size === 1){
    const a = [...agents][0];
    if(a === 'ming') return 'pastel-coral';
    if(a === 'hao') return 'pastel-blue';
    if(a === 'kai') return 'pastel-coral';
    if(a === 'jun') return 'pastel-green';
    if(a === 'feng') return 'pastel-purple';
    if(a === 'lin') return 'pastel-green';
  }
  const themes = ['pastel-blue', 'pastel-yellow', 'pastel-green', 'pastel-coral', 'pastel-purple'];
  return themes[dateNum % themes.length];
}

function getTaskIconInfo(j){
  // Ming (Creative Orchestrator / Briefing)
  if(j.agent === 'ming'){
    return {
      bg: 'rgba(234, 88, 12, 0.12)',
      color: '#ea580c',
      svg: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2"></path><rect x="8" y="2" width="8" height="4" rx="1" ry="1"></rect><path d="M9 12h6"></path><path d="M9 16h6"></path></svg>'
    };
  }
  // Hao (Strategy / Market Research)
  if(j.agent === 'hao'){
    return {
      bg: 'rgba(37, 99, 235, 0.12)',
      color: '#2563eb',
      svg: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"></circle><circle cx="12" cy="12" r="6"></circle><circle cx="12" cy="12" r="2"></circle></svg>'
    };
  }
  // Kai (Copywriting / Hook)
  if(j.agent === 'kai'){
    return {
      bg: 'rgba(6, 182, 212, 0.12)',
      color: '#0891b2',
      svg: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 19l7-7 3 3-7 7-3-3z"></path><path d="M18 13l-1.5-7.5L2 2l3.5 14.5L13 18l5-5z"></path><path d="M2 2l7.586 7.586"></path><circle cx="11" cy="11" r="2"></circle></svg>'
    };
  }
  // Jun (Editorial Calendar)
  if(j.agent === 'jun'){
    return {
      bg: 'rgba(16, 185, 129, 0.12)',
      color: '#059669',
      svg: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="18" rx="2" ry="2"></rect><line x1="16" y1="2" x2="16" y2="6"></line><line x1="8" y1="2" x2="8" y2="6"></line><line x1="3" y1="10" x2="21" y2="10"></line></svg>'
    };
  }
  // Feng (Metrics & Analytics)
  if(j.agent === 'feng'){
    return {
      bg: 'rgba(139, 92, 246, 0.12)',
      color: '#7c3aed',
      svg: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><line x1="18" y1="20" x2="18" y2="10"></line><line x1="12" y1="20" x2="12" y2="4"></line><line x1="6" y1="20" x2="6" y2="14"></line></svg>'
    };
  }
  // Lin (Client Relations & WhatsApp CRM)
  if(j.agent === 'lin'){
    return {
      bg: 'rgba(16, 185, 129, 0.12)',
      color: '#10b981',
      svg: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"></path><circle cx="9" cy="7" r="4"></circle><polyline points="16 11 18 13 22 9"></polyline></svg>'
    };
  }
  // Meeting / Rapat
  if(j.type === 'meeting'){
    return {
      bg: 'rgba(245, 158, 11, 0.12)',
      color: '#d97706',
      svg: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"></path><circle cx="9" cy="7" r="4"></circle><path d="M23 21v-2a4 4 0 0 0-3-3.87"></path><path d="M16 3.13a4 4 0 0 1 0 7.75"></path></svg>'
    };
  }
  // Default / System
  return {
    bg: 'rgba(100, 116, 139, 0.12)',
    color: '#64748b',
    svg: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"></circle><polyline points="12 6 12 12 16 14"></polyline></svg>'
  };
}

// ------------------------ Calendar Navigation & Views
function prevMonth(){
  viewDate.setMonth(viewDate.getMonth() - 1);
  selectedDate = new Date(viewDate.getFullYear(), viewDate.getMonth(), 1);
  renderCalendar();
}

function nextMonth(){
  viewDate.setMonth(viewDate.getMonth() + 1);
  selectedDate = new Date(viewDate.getFullYear(), viewDate.getMonth(), 1);
  renderCalendar();
}

function goToday(){
  viewDate = new Date();
  selectedDate = new Date();
  renderCalendar();
}

function switchView(view){
  activeView = view;
  if(view === 'month'){
    $('cal-month-view').style.display = 'block';
    $('cal-agenda-view').style.display = 'none';
    $('btn-v-month').classList.add('active');
    $('btn-v-agenda').classList.remove('active');
  } else {
    $('cal-month-view').style.display = 'none';
    $('cal-agenda-view').style.display = 'flex';
    $('btn-v-month').classList.remove('active');
    $('btn-v-agenda').classList.add('active');
    renderAgenda();
  }
}

function switchAsideTab(tab){
  const tabs = ['tasks', 'cases', 'feed'];
  tabs.forEach(t => {
    const btn = $('tab-btn-' + t);
    const view = $('aside-view-' + t);
    if(btn) btn.classList.toggle('on', t === tab);
    if(view) view.style.display = (t === tab) ? 'flex' : 'none';
  });
}

function setFilter(agent){
  activeFilter = agent;
  document.querySelectorAll('#filter-pills .cal-fpill').forEach(p => {
    p.classList.toggle('active', p.getAttribute('data-agent') === agent);
  });
  renderCalendar();
  if(activeView === 'agenda') renderAgenda();
}

function getFilteredJobs(){
  return jobs.filter(j => {
    if(j.type === 'watchdog') return false;
    if(activeFilter === 'all') return true;
    if(activeFilter === 'meeting') return j.type === 'meeting';
    return j.agent === activeFilter;
  });
}

function renderCalendar(){
  const yr = viewDate.getFullYear();
  const mo = viewDate.getMonth();
  $('cal-month-title').textContent = `${MONTHS[mo]} ${yr}`;

  const grid = $('cal-grid');
  grid.innerHTML = '';

  const firstDay = new Date(yr, mo, 1);
  const totalDays = new Date(yr, mo + 1, 0).getDate();
  const prevMonthTotal = new Date(yr, mo, 0).getDate();
  // Monday as index 0:
  const startDow = (firstDay.getDay() + 6) % 7;

  const today = new Date();
  const isThisMonth = (today.getFullYear() === yr && today.getMonth() === mo);
  const todayDate = today.getDate();

  const filJobs = getFilteredJobs();

  // Leading days
  for(let i = startDow - 1; i >= 0; i--){
    const dNum = prevMonthTotal - i;
    const cell = document.createElement('div');
    cell.className = 'cal-day other-month';
    cell.innerHTML = `<span class="cal-day-num">${dNum}</span>`;
    grid.append(cell);
  }

  // Days of month
  for(let d = 1; d <= totalDays; d++){
    const cell = document.createElement('div');
    const cellDate = new Date(yr, mo, d);
    const dayJobs = filJobs.filter(j => matchCronDate(j.cron, cellDate));
    const count = dayJobs.length;

    const isSel = selectedDate && selectedDate.getFullYear() === yr && selectedDate.getMonth() === mo && selectedDate.getDate() === d;
    const isToday = isThisMonth && d === todayDate;

    if(count === 0){
      cell.className = 'cal-day empty' + (isToday ? ' today' : '') + (isSel ? ' selected' : '');
      cell.innerHTML = `<span class="cal-day-num">${d}</span>`;
    } else {
      const pTheme = getPastelTheme(d, dayJobs);
      cell.className = `cal-day has-tasks ${pTheme}` + (isToday ? ' today' : '') + (isSel ? ' selected' : '');
      cell.innerHTML = `
        <span class="cal-day-num">${d}</span>
        <span class="day-tasks-badge">${count} tugas</span>
      `;
    }

    cell.onclick = () => {
      selectedDate = new Date(yr, mo, d);
      document.querySelectorAll('.cal-day').forEach(el => el.classList.remove('selected'));
      cell.classList.add('selected');
      renderSelectedDayTasks(selectedDate);
      switchAsideTab('tasks');
    };

    grid.append(cell);
  }

  // Trailing days to fill 7 columns
  const remaining = (7 - ((startDow + totalDays) % 7)) % 7;
  for(let d = 1; d <= remaining; d++){
    const cell = document.createElement('div');
    cell.className = 'cal-day other-month';
    cell.innerHTML = `<span class="cal-day-num">${d}</span>`;
    grid.append(cell);
  }

  // Also render selected day tasks list on right panel
  renderSelectedDayTasks(selectedDate);
}

function renderSelectedDayTasks(date){
  if(!date) date = new Date();
  const yr = date.getFullYear();
  const mo = date.getMonth();
  const d = date.getDate();
  const dayNames = ['Minggu', 'Senin', 'Selasa', 'Rabu', 'Kamis', 'Jumat', 'Sabtu'];
  const dow = dayNames[date.getDay()].toUpperCase();
  const fullDate = `${date.getDate()} ${MONTHS[mo]} ${yr}`;

  const heading = $('sel-date-title');
  if(heading) heading.textContent = `${dow}, ${fullDate}`;

  const filJobs = getFilteredJobs();
  const dayJobs = filJobs.filter(j => matchCronDate(j.cron, date));
  dayJobs.sort((a,b) => getCronTimeStr(a.cron).localeCompare(getCronTimeStr(b.cron)));

  const sub = $('sel-date-sub');
  if(sub) sub.textContent = `${dayJobs.length} rutinitas terjadwal`;

  const list = $('sel-tasks-list');
  if(!list) return;
  list.innerHTML = '';

  if(!dayJobs.length){
    list.innerHTML = `
      <div class="tasks-empty-state">
        <div class="tasks-empty-icon">🗓️</div>
        <div class="tasks-empty-title">Tidak ada tugas</div>
        <div class="tasks-empty-desc">Belum ada rutinitas yang dijadwalkan untuk ${dow.toLowerCase()}, ${d} ${MONTHS[mo]}.</div>
        <button class="cal-btn primary" style="display:__OWNERDISPLAY__;margin-top:10px;" onclick="openAddModal()">+ Buat Jadwal Baru</button>
      </div>
    `;
    return;
  }

  dayJobs.forEach(j => {
    const card = document.createElement('div');
    card.className = 'task-item-card';

    const iconInfo = getTaskIconInfo(j);
    const timeStr = getCronTimeStr(j.cron) ? `${getCronTimeStr(j.cron)} WIB` : 'Terjadwal';
    const displayTitle = formatTaskTitle(j.name);
    const agentAlias = j.agent_alias || (j.type === 'meeting' ? 'Rapat Tim' : 'Sistem');
    const agentCol = j.agent_color || '#2563eb';

    card.innerHTML = `
      <div class="task-icon-box" style="background:${iconInfo.bg}; color:${iconInfo.color};">
        ${iconInfo.svg}
      </div>
      <div class="task-content">
        <div class="task-title" title="${escapeHtml(j.name)}">${escapeHtml(displayTitle)}</div>
        <div class="task-meta">
          <span style="font-weight:600;color:var(--fg);">${timeStr}</span>
          <span>·</span>
          <span class="task-agent-tag" style="background:${agentCol}22;color:${agentCol};">${escapeHtml(agentAlias)}</span>
        </div>
      </div>
      <div class="task-act-arrow" title="Buka Detail">➔</div>
    `;

    card.onclick = () => openDetailModal(j);
    list.append(card);
  });
}

function renderAgenda(){
  const wrap = $('cal-agenda-view');
  wrap.innerHTML = '';
  const filJobs = getFilteredJobs();
  if(!filJobs.length){
    wrap.innerHTML = '<div class="mut" style="padding:20px;text-align:center;">Tidak ada rutinitas terjadwal untuk filter ini.</div>';
    return;
  }

  // Sort by next execution time
  filJobs.sort((a,b) => (a.next || 9999999999) - (b.next || 9999999999));

  filJobs.forEach(j => {
    const card = document.createElement('div');
    card.className = 'agenda-card';
    const col = j.agent_color || '#2563eb';
    card.style.borderLeftColor = col;

    const timeDesc = describeCron(j.cron);
    const nextDesc = j.next ? fmtDate(j.next) : 'Belum terjadwal';

    card.innerHTML = `
      <div class="agenda-info">
        <div class="agenda-title-row">
          <span style="width:8px;height:8px;border-radius:50%;background:${col}"></span>
          <span class="agenda-title">${escapeHtml(j.name)}</span>
          <span class="badge" style="background:${col}22;color:${col};border:1px solid ${col}44;font-size:11px;">${escapeHtml(j.agent_alias || 'Rapat')}</span>
          <span class="agenda-cron">${escapeHtml(j.cron)}</span>
        </div>
        <div class="agenda-prompt">${escapeHtml(j.prompt || '')}</div>
        <div style="display:flex;gap:14px;font-size:11.5px;color:var(--mut);margin-top:2px;">
          <span>⏰ <b>Jadwal:</b> ${timeDesc}</span>
          <span>⚡ <b>Berikutnya:</b> <span style="color:var(--ac);font-weight:600;">${nextDesc}</span></span>
        </div>
      </div>
      <div class="agenda-actions">
        <button class="cal-btn" onclick="openDetailModal(${JSON.stringify(j).replace(/"/g, '&quot;')})">Detail</button>
        <button class="cal-btn primary" style="display:__OWNERDISPLAY__" onclick="runJob('${j.id}','${j.name.replace(/'/g, "\\'")}')">⚡ Jalankan</button>
      </div>
    `;
    wrap.append(card);
  });
}

// ------------------------ Team Strip
function renderTeamStrip(){
  const ts = $('team-strip');
  ts.innerHTML = '';
  agents.forEach(a => {
    const card = document.createElement('div');
    card.className = 'tm-card';
    card.id = 'agent-card-' + a.name;
    const col = a.color || '#2563eb';
    const initial = (a.alias || a.name || 'A')[0].toUpperCase();
    const routineCount = jobs.filter(j => j.agent === a.name).length;

    card.innerHTML = `
      <div class="tm-head">
        <div class="tm-avatar" style="background:${col}">${initial}</div>
        <div>
          <div class="tm-title">${(a.role==='head'?'★ ':a.role==='orchestrator'?'◆ ':'') + (a.alias || a.name)}</div>
          <div class="tm-role">${a.division || 'brandstoria'}</div>
        </div>
        <div class="tm-dot" id="dot-${a.name}" style="background:${LED[a.status]||LED.idle}"></div>
      </div>
      <div class="tm-status" id="tx-${a.name}">${a.text || 'Siaga'}</div>
      <div class="tm-badge">${routineCount} rutinitas terjadwal</div>
    `;
    ts.append(card);
  });
}

function updTeamStrip(){
  agents.forEach(a => {
    const dot = $('dot-' + a.name);
    const tx = $('tx-' + a.name);
    if(dot) dot.style.background = LED[a.status] || LED.idle;
    if(tx) tx.textContent = a.text || 'Siaga';
  });
  const w = agents.filter(a => ['thinking','tool','delegating','chatting'].includes(a.status)).length;
  const p = agents.filter(a => a.status === 'waiting_approval').length;
  $('stats').textContent = `${w} aktif · ${p} butuh review · ${agents.length - w - p} siaga`;
}

// ------------------------ Cases & Feed
function renderCases(){
  const el = $('cases');
  el.innerHTML = '';
  const nCases = $('n-cases');
  if(nCases) nCases.textContent = cases.length;
  if(!cases.length){ el.textContent = 'Belum ada case.'; return; }
  cases.slice(0, 12).forEach(c => {
    const d = document.createElement('div');
    d.className = 'cs';
    const b = document.createElement('b'), s = document.createElement('span'), t = document.createElement('span');
    b.textContent = c.case_id;
    s.className = 'chip';
    s.textContent = c.case_status;
    s.style.background = CST[c.case_status] || '#555';
    t.textContent = c.title || '';
    t.className = 'mut';
    d.append(b, s, t);
    el.append(d);
  });
}

function addFeed(f){
  const a = agents.find(x => x.name === f.agent);
  const d = document.createElement('div');
  d.className = 'fi';
  d.innerHTML = '<span class="dot"></span><span class="t"></span><span class="x"></span>';
  d.children[0].style.background = a ? a.color : '#888';
  d.children[1].textContent = fmtT(f.ts);
  d.children[2].textContent = (a ? (a.alias || a.name) : (f.agent === 'manusia' ? 'Manusia' : f.agent || '')) + ': ' + f.text;
  $('feed').prepend(d);
  while($('feed').children.length > 60) $('feed').lastChild.remove();
}

// ------------------------ Modals & Actions
function openDetailModal(job){
  selectedJob = job;
  $('md-title').textContent = formatTaskTitle(job.name);
  $('md-avatar').textContent = (job.agent_alias || 'R')[0].toUpperCase();
  $('md-avatar').style.background = job.agent_color || '#2563eb';
  $('md-agent-name').textContent = job.agent_alias || 'Rapat Tim';
  $('md-job-type').textContent = job.type === 'meeting' ? 'Rapat Perusahaan' : 'Rutinitas Terjadwal Agen';
  $('md-cron-chip').textContent = job.cron;
  $('md-schedule-desc').textContent = describeCron(job.cron);
  $('md-next-run').textContent = job.next ? fmtDate(job.next) : 'Belum terjadwal';
  $('md-prompt').textContent = job.prompt || '(Tidak ada prompt khusus)';
  $('modal-detail').style.display = 'flex';
}

function closeDetailModal(){
  $('modal-detail').style.display = 'none';
  selectedJob = null;
}

function openAddModal(){
  $('modal-add').style.display = 'flex';
  $('add-error').style.display = 'none';
}

function closeAddModal(){
  $('modal-add').style.display = 'none';
}

function fillCron(expr){
  $('add-cron').value = expr;
}

async function runJob(jobId, jobName){
  try {
    showToast(`⏳ Memicu rutinitas '${jobName}'...`);
    const res = await fetch(`/api/crons/${encodeURIComponent(jobId)}/run`, {method:'POST'});
    const data = await res.json();
    if(res.ok && data.ok){
      showToast(`✓ Rutinitas '${jobName}' berhasil dijalankan!`);
      setTimeout(fetchState, 1500);
    } else {
      showToast(`Gagal: ${data.error || 'Terjadi kesalahan'}`, true);
    }
  } catch(err){
    showToast(`Error: ${err.message}`, true);
  }
}

async function triggerCurrentJob(){
  if(!selectedJob) return;
  const btn = $('btn-run-job');
  const oldText = btn.textContent;
  btn.disabled = true;
  btn.textContent = 'Menjalankan…';
  await runJob(selectedJob.id, selectedJob.name);
  btn.disabled = false;
  btn.textContent = oldText;
  closeDetailModal();
}

async function submitAddJob(){
  const agent = $('add-agent').value;
  const name = $('add-name').value.trim();
  const cron = $('add-cron').value.trim();
  const prompt = $('add-prompt').value.trim();
  const errBox = $('add-error');
  errBox.style.display = 'none';

  if(!name || !cron || !prompt){
    errBox.textContent = 'Harap lengkapi semua kolom formulir.';
    errBox.style.display = 'block';
    return;
  }

  const btn = $('btn-submit-add');
  btn.disabled = true;
  btn.textContent = 'Menyimpan…';

  try {
    const res = await fetch('/api/crons/add', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({agent, name, cron, prompt})
    });
    const data = await res.json();
    if(res.ok && data.ok){
      showToast(`✓ Jadwal '${name}' berhasil ditambahkan ke ${agent}!`);
      closeAddModal();
      $('add-name').value = '';
      $('add-prompt').value = '';
      await fetchState();
    } else {
      errBox.textContent = data.error || 'Gagal menambahkan jadwal.';
      errBox.style.display = 'block';
    }
  } catch(err){
    errBox.textContent = err.message;
    errBox.style.display = 'block';
  } finally {
    btn.disabled = false;
    btn.textContent = 'Simpan & Jadwalkan';
  }
}

// ------------------------ State & Stream
async function fetchState(){
  try {
    const res = await fetch('/office/api/state' + (TOKEN ? '?v=' + encodeURIComponent(TOKEN) : ''));
    if(res.ok){
      const data = await res.json();
      if(data.crons){
        jobs = data.crons;
        const totalAct = jobs.filter(j => j.type !== 'watchdog').length;
        $('cal-total-badge').textContent = `${totalAct} Rutinitas`;
        renderCalendar();
        if(activeView === 'agenda') renderAgenda();
        if(agents.length) renderTeamStrip();
      }
    }
  } catch(e){
    console.error('Failed to fetch state:', e);
  }
}

function connect(){
  const es = new EventSource('/office/stream' + (TOKEN ? '?v=' + encodeURIComponent(TOKEN) : ''));
  es.onopen = () => $('conn').textContent = 'terhubung';
  es.onerror = () => $('conn').textContent = 'terputus, menyambung ulang…';
  es.onmessage = m => {
    const e = JSON.parse(m.data);
    if(e.type === 'snapshot'){
      feed = e.feed || [];
      $('feed').innerHTML = '';
      cases = e.cases || [];
      agents = e.agents || [];
      renderTeamStrip();
      updTeamStrip();
      renderCases();
      feed.slice(-40).forEach(addFeed);
    } else if(e.type === 'status'){
      const a = agents.find(x => x.name === e.agent);
      if(a){ a.status = e.status; a.text = e.text; updTeamStrip(); }
    } else if(e.type === 'feed'){
      addFeed(e);
    } else if(e.type === 'case'){
      const i = cases.findIndex(c => c.case_id === e.case_id);
      const row = {case_id: e.case_id, case_status: e.case_status, title: e.title};
      if(i >= 0) cases[i] = row; else cases.unshift(row);
      renderCases();
    }
  };
}

fetchState();
connect();
</script>
"""
