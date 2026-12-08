"""Halaman Antarmuka WhatsApp Bridge & RAG Memory untuk AI Office.
Menghubungkan Baileys WhatsApp Multi-Device dengan asisten AI Office (Ming).
Pesan dijawab otomatis berdasarkan dokumen markdown di Memori (RAG).
"""
from __future__ import annotations

import html
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING

from core.vault import split_front

if TYPE_CHECKING:
    from core.runtime import Runtime

WHATSAPP_CSS = r"""
<style>
.wa-wrap { display: flex; flex-direction: column; gap: 22px; max-width: 1200px; margin: 0 auto; }
.wa-header { display: flex; justify-content: space-between; align-items: flex-start; flex-wrap: wrap; gap: 14px; }
.wa-header h1 { margin: 0 0 6px 0; font-size: 24px; font-weight: 700; color: var(--fg); }
.wa-header p { margin: 0; color: var(--mut); font-size: 13px; max-width: 780px; line-height: 1.5; }

/* Stats Bar */
.wa-stats-bar { display: flex; gap: 12px; flex-wrap: wrap; margin-bottom: 2px; }
.wa-stat-chip {
  background: var(--card); border: 1px solid var(--bd); border-radius: 8px; padding: 6px 12px;
  display: inline-flex; align-items: center; gap: 8px; font-size: 12.5px; font-weight: 500; color: var(--fg);
}
.wa-stat-dot { width: 8px; height: 8px; border-radius: 50%; }
.wa-dot-green { background: #22c55e; box-shadow: 0 0 8px #22c55e; }
.wa-dot-yellow { background: #eab308; box-shadow: 0 0 8px #eab308; }
.wa-dot-red { background: #ef4444; }

/* Grid layout */
.wa-grid-top { display: grid; grid-template-columns: minmax(340px, 420px) 1fr; gap: 20px; }
@media (max-width: 900px) {
  .wa-grid-top { grid-template-columns: 1fr; }
}

/* Card base */
.wa-card {
  background: var(--card); border: 1px solid var(--bd); border-radius: 12px; padding: 20px;
  display: flex; flex-direction: column; gap: 16px; position: relative;
}
.wa-card-title {
  margin: 0; font-size: 16px; font-weight: 700; color: var(--fg); display: flex;
  align-items: center; justify-content: space-between; gap: 8px;
}

/* QR & Bridge Box */
.wa-bridge-box {
  display: flex; flex-direction: column; align-items: center; justify-content: center;
  padding: 18px; border-radius: 10px; background: rgba(0,0,0,0.15); border: 1px dashed var(--bd);
  min-height: 260px; text-align: center;
}
.wa-qr-img {
  width: 210px; height: 210px; border-radius: 8px; background: #ffffff; padding: 8px;
  box-shadow: 0 6px 18px rgba(0,0,0,0.25);
}
.wa-status-badge {
  display: inline-flex; align-items: center; gap: 6px; padding: 4px 10px; border-radius: 20px;
  font-size: 12px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.5px;
}
.wa-status-connected { background: rgba(34, 197, 94, 0.15); color: #22c55e; border: 1px solid rgba(34, 197, 94, 0.3); }
.wa-status-qr { background: rgba(234, 179, 8, 0.15); color: #eab308; border: 1px solid rgba(234, 179, 8, 0.3); }
.wa-status-offline { background: rgba(239, 68, 68, 0.15); color: #ef4444; border: 1px solid rgba(239, 68, 68, 0.3); }
.wa-status-connecting { background: rgba(59, 130, 246, 0.15); color: #3b82f6; border: 1px solid rgba(59, 130, 246, 0.3); }

/* Buttons */
.wa-btn {
  display: inline-flex; align-items: center; justify-content: center; gap: 6px;
  padding: 8px 14px; border-radius: 6px; font-size: 13px; font-weight: 600; cursor: pointer;
  border: 1px solid transparent; transition: all .15s ease; text-decoration: none;
}
.wa-btn-primary { background: #22c55e; color: #0f172a; border-color: #16a34a; }
.wa-btn-primary:hover { background: #16a34a; }
.wa-btn-danger { background: rgba(239, 68, 68, 0.1); color: #ef4444; border-color: rgba(239, 68, 68, 0.3); }
.wa-btn-danger:hover { background: rgba(239, 68, 68, 0.2); }
.wa-btn-sec { background: var(--card); color: var(--fg); border-color: var(--bd); }
.wa-btn-sec:hover { background: var(--stagebg); }

/* Docs List */
.wa-doc-chip {
  display: flex; align-items: center; justify-content: space-between; padding: 9px 12px;
  background: rgba(255,255,255,0.02); border: 1px solid var(--bd); border-radius: 8px;
  font-size: 12.5px;
}
.wa-doc-name { font-weight: 600; color: var(--fg); }
.wa-doc-badge { font-size: 10.5px; padding: 2px 6px; border-radius: 4px; background: rgba(37,99,235,0.12); color: var(--ac); }

/* Simulator Form */
.wa-sim-wrap { display: flex; flex-direction: column; gap: 12px; }
.wa-input {
  width: 100%; box-sizing: border-box; background: var(--stagebg); border: 1px solid var(--bd);
  border-radius: 8px; padding: 10px 12px; color: var(--fg); font-size: 13px; outline: none;
}
.wa-input:focus { border-color: var(--ac); }
.wa-sim-presets { display: flex; gap: 8px; flex-wrap: wrap; }
.wa-preset-btn {
  background: var(--stagebg); border: 1px solid var(--bd); border-radius: 16px; padding: 4px 10px;
  font-size: 11.5px; color: var(--mut); cursor: pointer; transition: all .15s;
}
.wa-preset-btn:hover { color: var(--fg); border-color: var(--ac); }

.wa-preview-bubble {
  background: #005c4b; color: #e9edef; padding: 12px 14px; border-radius: 10px 10px 2px 10px;
  max-width: 90%; font-size: 13px; line-height: 1.5; white-space: pre-wrap; margin-left: auto;
  box-shadow: 0 2px 6px rgba(0,0,0,0.2);
}

/* Chat Table */
.wa-table { width: 100%; border-collapse: collapse; font-size: 12.5px; }
.wa-table th { text-align: left; padding: 10px 12px; border-bottom: 1px solid var(--bd); color: var(--mut); font-weight: 600; }
.wa-table td { padding: 12px; border-bottom: 1px solid rgba(255,255,255,0.05); color: var(--fg); vertical-align: top; }
.wa-badge-pill { font-size: 11px; padding: 2px 7px; border-radius: 4px; font-weight: 600; display: inline-block; }
</style>
"""

WHATSAPP_JS = r"""
<script>
async function checkWaStatus() {
  try {
    const res = await fetch('/api/whatsapp/status');
    const data = await res.json();
    updateWaUi(data);
  } catch (err) {
    updateWaUi({ status: 'disconnected', qr: null });
  }
}

function updateWaUi(data) {
  const status = data.status || 'disconnected';
  const qr = data.qr;
  const badgeCont = document.getElementById('wa-badge-container');
  const boxCont = document.getElementById('wa-bridge-box');
  const btnStart = document.getElementById('btn-start-bridge');
  const btnReconnect = document.getElementById('btn-reconnect');
  const btnLogout = document.getElementById('btn-logout');
  const btnStop = document.getElementById('btn-stop-bridge');

  if (!badgeCont || !boxCont) return;

  if (status === 'connected') {
    badgeCont.innerHTML = '<span class="wa-status-badge wa-status-connected"><span class="wa-stat-dot wa-dot-green"></span> WhatsApp Terhubung</span>';
    boxCont.innerHTML = `
      <div style="display:flex;flex-direction:column;align-items:center;gap:12px;">
        <div style="width:58px;height:58px;border-radius:50%;background:rgba(34,197,94,0.15);display:flex;align-items:center;justify-content:center;color:#22c55e;">
          <svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><path d="M20 6L9 17l-5-5"></path></svg>
        </div>
        <div style="font-size:15px;font-weight:700;color:var(--fg);">WhatsApp Siap & Aktif</div>
        <div style="font-size:12.5px;color:var(--mut);max-width:280px;line-height:1.4;">
          Sesi Baileys terhubung. Setiap pesan WhatsApp masuk akan otomatis diproses dan dijawab oleh Ming dengan RAG Markdown.
        </div>
      </div>
    `;
    if (btnStart) btnStart.style.display = 'none';
    if (btnReconnect) btnReconnect.style.display = 'none';
    if (btnLogout) btnLogout.style.display = 'inline-flex';
    if (btnStop) btnStop.style.display = 'none';
  } else if (status === 'qr_ready' && qr) {
    badgeCont.innerHTML = '<span class="wa-status-badge wa-status-qr"><span class="wa-stat-dot wa-dot-yellow"></span> Menunggu Scan QR</span>';
    boxCont.innerHTML = `
      <div style="display:flex;flex-direction:column;align-items:center;gap:12px;">
        <img src="${qr}" class="wa-qr-img" alt="WhatsApp QR Code" />
        <div style="font-size:13px;font-weight:700;color:#eab308;">Scan dengan WhatsApp di Ponsel Anda</div>
        <div style="font-size:11.5px;color:var(--mut);max-width:300px;line-height:1.4;">
          Buka WhatsApp di HP > Menu Titik Tiga / Pengaturan > <strong>Perangkat Tertaut (Linked Devices)</strong> > Arahkan kamera ke QR code di atas.
        </div>
      </div>
    `;
    if (btnStart) btnStart.style.display = 'none';
    if (btnReconnect) btnReconnect.style.display = 'inline-flex';
    if (btnLogout) btnLogout.style.display = 'none';
    if (btnStop) btnStop.style.display = 'inline-flex';
  } else if (status === 'connecting') {
    badgeCont.innerHTML = '<span class="wa-status-badge wa-status-connecting"><span class="wa-stat-dot wa-dot-yellow"></span> Menghubungkan...</span>';
    boxCont.innerHTML = `
      <div style="display:flex;flex-direction:column;align-items:center;gap:10px;">
        <div style="font-size:24px;">⏳</div>
        <div style="font-size:14px;font-weight:600;color:var(--fg);">Menghubungkan ke WhatsApp...</div>
        <div style="font-size:12px;color:var(--mut);">Sedang menginisialisasi Baileys Multi-Device socket...</div>
      </div>
    `;
    if (btnStart) btnStart.style.display = 'none';
    if (btnReconnect) btnReconnect.style.display = 'inline-flex';
    if (btnLogout) btnLogout.style.display = 'none';
    if (btnStop) btnStop.style.display = 'inline-flex';
  } else if (status === 'logged_out') {
    const errDetail = data.lastError ? `<div style="font-size:11.5px;color:#f59e0b;margin-top:2px;">Info: ${String(data.lastError).replace(/[<>&]/g, '')}</div>` : '';
    badgeCont.innerHTML = '<span class="wa-status-badge wa-status-offline"><span class="wa-stat-dot wa-dot-red"></span> Sesi Terputus / Perlu Scan</span>';
    boxCont.innerHTML = `
      <div style="display:flex;flex-direction:column;align-items:center;gap:10px;">
        <div style="font-size:24px;">🔄</div>
        <div style="font-size:14px;font-weight:600;color:var(--fg);">Sesi WhatsApp Terputus atau QR Kedaluwarsa</div>
        <div style="font-size:12px;color:var(--mut);max-width:290px;line-height:1.4;">
          Klik <strong>Scan Ulang / Reconnect</strong> di bawah untuk membuat QR code baru, atau <strong>Tutup Bridge</strong> untuk menjeda.
        </div>
        ${errDetail}
      </div>
    `;
    if (btnStart) btnStart.style.display = 'none';
    if (btnReconnect) btnReconnect.style.display = 'inline-flex';
    if (btnLogout) btnLogout.style.display = 'none';
    if (btnStop) btnStop.style.display = 'inline-flex';
  } else {
    badgeCont.innerHTML = '<span class="wa-status-badge wa-status-offline"><span class="wa-stat-dot wa-dot-red"></span> Bridge Offline</span>';
    boxCont.innerHTML = `
      <div style="display:flex;flex-direction:column;align-items:center;gap:10px;">
        <div style="font-size:24px;">🔌</div>
        <div style="font-size:14px;font-weight:600;color:var(--fg);">WhatsApp Bridge Tidak Aktif</div>
        <div style="font-size:12px;color:var(--mut);max-width:280px;line-height:1.4;">
          Klik tombol di bawah untuk menyalakan daemon Baileys dan memunculkan QR Code pairing.
        </div>
      </div>
    `;
    if (btnStart) btnStart.style.display = 'inline-flex';
    if (btnReconnect) btnReconnect.style.display = 'none';
    if (btnLogout) btnLogout.style.display = 'none';
    if (btnStop) btnStop.style.display = 'none';
  }
}

async function startBridge() {
  const btn = document.getElementById('btn-start-bridge');
  if (btn) { btn.disabled = true; btn.innerText = 'Menyalakan...'; }
  try {
    const res = await fetch('/api/whatsapp/daemon/start', { method: 'POST' });
    const data = await res.json();
    setTimeout(checkWaStatus, 1500);
  } catch (e) {
    alert('Gagal menyalakan bridge: ' + e);
  } finally {
    if (btn) { btn.disabled = false; btn.innerText = 'Nyalakan Bridge'; }
  }
}

async function reconnectBridge() {
  const btn = document.getElementById('btn-reconnect');
  if (btn) { btn.disabled = true; btn.innerText = 'Meminta QR...'; }
  try {
    await fetch('/api/whatsapp/reconnect', { method: 'POST' });
    setTimeout(checkWaStatus, 1500);
  } catch (e) {
    alert('Gagal reconnect: ' + e);
  } finally {
    if (btn) { btn.disabled = false; btn.innerText = 'Scan Ulang / Reconnect'; }
  }
}

async function logoutBridge() {
  if (!confirm('Putuskan koneksi sesi WhatsApp ini? Anda harus scan QR ulang jika ingin menghubungkannya kembali.')) return;
  const btn = document.getElementById('btn-logout');
  if (btn) btn.disabled = true;
  try {
    await fetch('/api/whatsapp/logout', { method: 'POST' });
    setTimeout(checkWaStatus, 1000);
  } catch (e) {
    alert('Gagal logout: ' + e);
  } finally {
    if (btn) btn.disabled = false;
  }
}

async function stopBridge() {
  const btn = document.getElementById('btn-stop-bridge');
  if (btn) { btn.disabled = true; btn.innerText = 'Menutup...'; }
  try {
    await fetch('/api/whatsapp/stop', { method: 'POST' });
    setTimeout(checkWaStatus, 800);
  } catch (e) {
    alert('Gagal menutup bridge: ' + e);
  } finally {
    if (btn) { btn.disabled = false; btn.innerText = 'Tutup Bridge'; }
  }
}

function setSimText(txt) {
  const inp = document.getElementById('sim-input');
  if (inp) inp.value = txt;
}

async function runSimTest() {
  const input = document.getElementById('sim-input');
  if (!input) return;
  const txt = input.value.trim();
  if (!txt) return;

  const btn = document.getElementById('btn-sim-send');
  const resBox = document.getElementById('sim-result-box');
  const bubbleOut = document.getElementById('sim-bubble-output');
  const docsOut = document.getElementById('sim-referenced-docs');

  if (btn) { btn.disabled = true; btn.innerText = 'Memproses...'; }
  if (bubbleOut) bubbleOut.innerText = 'Ming sedang membaca dokumen markdown dan merangkai balasan...';
  if (docsOut) docsOut.innerText = '';
  if (resBox) resBox.style.display = 'block';

  try {
    const res = await fetch('/api/whatsapp/test-chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message: txt, name: 'Penguji Dashboard' })
    });
    const data = await res.json();
    if (data.ok) {
      if (bubbleOut) bubbleOut.innerText = data.reply;
      if (docsOut) {
        if (data.used_docs && data.used_docs.length > 0) {
          docsOut.innerText = '📚 Referensi: ' + data.used_docs.join(', ');
        } else {
          docsOut.innerText = 'ℹ️ Menggunakan profil umum';
        }
      }
    } else {
      if (bubbleOut) bubbleOut.innerText = 'Terjadi kesalahan: ' + (data.error || 'Gagal memproses pesan');
    }
  } catch (err) {
    if (bubbleOut) bubbleOut.innerText = 'Error menghubungi server: ' + err;
  } finally {
    if (btn) { btn.disabled = false; btn.innerText = 'Kirim Uji Coba'; }
  }
}

checkWaStatus();
setInterval(checkWaStatus, 3000);
</script>
"""


def render_whatsapp_page(rt: Runtime) -> str:
    from channels.whatsapp import get_bridge_status
    status_info = get_bridge_status(rt)
    raw_status = status_info.get("status", "disconnected")

    # Collect Markdown knowledge docs from vault
    knowledge_docs: list[dict] = []
    vault_root = rt.vault.root
    for folder_name in ("Klien", "Konteks", "SOP"):
        f_dir = vault_root / folder_name
        if f_dir.exists():
            for p in f_dir.glob("**/*.md"):
                if p.is_file():
                    rel_p = p.relative_to(vault_root).as_posix()
                    if "/_draf/" in rel_p or rel_p.startswith("Log/"):
                        continue
                    try:
                        meta, _ = split_front(p.read_text(encoding="utf-8", errors="replace"))
                        title = meta.get("title") or p.stem
                    except Exception:
                        title = p.stem
                    knowledge_docs.append({
                        "path": rel_p,
                        "title": title,
                        "folder": folder_name
                    })

    # Get recent WhatsApp interactions from DB
    chats = rt.db.q(
        "SELECT * FROM whatsapp_chats ORDER BY id DESC LIMIT 20"
    )

    port = getattr(rt.settings, "wa_bridge_port", 3002)
    agent_name = getattr(rt.settings, "wa_agent", "ming")
    agent_title = rt.agents.get(agent_name).cfg.title if agent_name in rt.agents else "Ming"

    if raw_status == "connected":
        badge_html = '<span class="wa-status-badge wa-status-connected"><span class="wa-stat-dot wa-dot-green"></span> WhatsApp Terhubung</span>'
    elif raw_status == "qr_ready":
        badge_html = '<span class="wa-status-badge wa-status-qr"><span class="wa-stat-dot wa-dot-yellow"></span> Menunggu Scan QR</span>'
    elif raw_status == "connecting":
        badge_html = '<span class="wa-status-badge wa-status-connecting"><span class="wa-stat-dot wa-dot-yellow"></span> Menghubungkan...</span>'
    else:
        badge_html = '<span class="wa-status-badge wa-status-offline"><span class="wa-stat-dot wa-dot-red"></span> Bridge Offline</span>'

    docs_html_list = []
    for d in knowledge_docs[:8]:
        docs_html_list.append(
            f'<div class="wa-doc-chip">'
            f'  <div class="wa-doc-name">📄 {html.escape(d["title"])}</div>'
            f'  <div class="wa-doc-badge">{html.escape(d["folder"])}</div>'
            f'</div>'
        )
    docs_block = "\n".join(docs_html_list) if docs_html_list else '<div style="color:var(--mut);font-size:12px;">Belum ada dokumen markdown di vault.</div>'

    chat_rows_html = []
    for c in chats:
        ts_str = datetime.fromtimestamp(c["ts"]).strftime("%d %b %H:%M") if c.get("ts") else "-"
        client_label = f"<strong>{html.escape(c.get('name') or 'Klien')}</strong><br><span style='color:var(--mut);font-size:11px'>{html.escape(c.get('phone') or '')}</span>"
        in_msg = html.escape(c.get("incoming_text") or "")
        out_msg = html.escape(c.get("reply_text") or "")
        c_status = c.get("status") or ""

        if c_status == "ignored_unrelated":
            badge_cell = '<span class="wa-badge-pill" style="background:rgba(239,68,68,0.15);color:#ef4444;">Diabaikan (Non-Loker)</span>'
            out_cell = f'<span style="color:var(--mut);font-style:italic;">{out_msg}</span>'
        elif c_status == "waiting_human":
            badge_cell = '<span class="wa-badge-pill" style="background:rgba(245,158,11,0.15);color:#f59e0b;">Menunggu Manual Human</span>'
            out_cell = f'<span style="color:#f59e0b;font-style:italic;">{out_msg}</span>'
        elif c.get("agent") == "human":
            badge_cell = '<span class="wa-badge-pill" style="background:rgba(59,130,246,0.15);color:#3b82f6;">Dijawab Manual (Human)</span>'
            out_cell = f'<span style="color:#38bdf8;">{out_msg}</span>'
        else:
            handler_who = (c.get("agent") or agent_name).capitalize()
            badge_cell = f'<span class="wa-badge-pill" style="background:rgba(34,197,94,0.15);color:#22c55e;">Dijawab {handler_who}</span>'
            out_cell = f'<span style="color:#38bdf8;">{out_msg}</span>'

        chat_rows_html.append(
            f'<tr>'
            f'  <td style="white-space:nowrap;color:var(--mut)">{ts_str}</td>'
            f'  <td>{client_label}</td>'
            f'  <td style="max-width:260px;word-break:break-word;">{in_msg}</td>'
            f'  <td style="max-width:320px;word-break:break-word;">{out_cell}</td>'
            f'  <td>{badge_cell}</td>'
            f'</tr>'
        )
    table_content = "\n".join(chat_rows_html) if chat_rows_html else '<tr><td colspan="5" style="text-align:center;color:var(--mut);padding:24px;">Belum ada riwayat pesan WhatsApp masuk. Pesan yang masuk akan otomatis dicatat di sini.</td></tr>'

    body_html = f"""
<div class="wa-wrap">
  <div class="wa-header">
    <div>
      <h1>WhatsApp Bridge & Otomasi RAG</h1>
      <p>Hubungkan WhatsApp bisnis Anda dengan AI Office. Agen <strong>{html.escape(agent_title)}</strong> akan membalas pesan masuk secara otomatis, sopan, dan akurat berdasarkan dokumen markdown yang tersimpan di Memori / Vault.</p>
    </div>
    <div style="display:flex;gap:8px;">
      <a href="/pengetahuan" class="wa-btn wa-btn-sec">
        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"></path><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"></path></svg>
        Buka Memori (RAG)
      </a>
      <button onclick="checkWaStatus()" class="wa-btn wa-btn-sec" title="Segarkan Status">
        🔄 Refresh
      </button>
    </div>
  </div>

  <div class="wa-stats-bar">
    <div class="wa-stat-chip">
      <span class="wa-stat-dot wa-dot-green"></span>
      Agen Handler: <strong>{html.escape(agent_title)}</strong>
    </div>
    <div class="wa-stat-chip">
      Port Bridge: <strong>{port}</strong>
    </div>
    <div class="wa-stat-chip">
      Dokumen Markdown Aktif: <strong>{len(knowledge_docs)} file</strong>
    </div>
    <div class="wa-stat-chip">
      Total Chat Dilayani: <strong>{len(chats)}</strong>
    </div>
    <div class="wa-stat-chip">
      <span class="wa-stat-dot wa-dot-green"></span>
      Filter Triage: <strong>Opsi A Aktif (Abaikan Non-Loker)</strong>
    </div>
  </div>

  <div class="wa-grid-top">
    <!-- Kolom Kiri: WhatsApp Bridge Connection Box -->
    <div class="wa-card">
      <div class="wa-card-title">
        <span>Koneksi WhatsApp (Baileys)</span>
        <span id="wa-badge-container">{badge_html}</span>
      </div>

      <div class="wa-bridge-box" id="wa-bridge-box">
        <div id="wa-box-loading" style="display:none;color:var(--mut);">Memeriksa status socket WhatsApp...</div>
        <div id="wa-box-content">
          <p style="color:var(--mut);font-size:12.5px;margin-bottom:12px;">Memuat data status...</p>
        </div>
      </div>

      <div style="display:flex;gap:8px;flex-wrap:wrap;" id="wa-actions-container">
        <button id="btn-start-bridge" onclick="startBridge()" class="wa-btn wa-btn-primary" style="flex:1;">
          Nyalakan Bridge
        </button>
        <button id="btn-reconnect" onclick="reconnectBridge()" class="wa-btn wa-btn-sec" style="flex:1;">
          Scan Ulang / Reconnect
        </button>
        <button id="btn-stop-bridge" onclick="stopBridge()" class="wa-btn wa-btn-danger" style="display:none;">
          Tutup Bridge
        </button>
        <button id="btn-logout" onclick="logoutBridge()" class="wa-btn wa-btn-danger">
          Logout
        </button>
      </div>
      <p style="margin:0;font-size:11px;color:var(--mut);line-height:1.4;">
        * Setelah terhubung, daemon Baileys akan tetap berjalan di background dan meneruskan pesan masuk ke AI Office secara realtime.
      </p>
    </div>

    <!-- Kolom Kanan: Simulator Uji Balasan RAG -->
    <div class="wa-card">
      <div class="wa-card-title">
        <span>Uji Coba Balasan Agen (RAG Simulator)</span>
        <span style="font-size:11px;padding:3px 8px;border-radius:4px;background:rgba(34,197,94,0.1);color:#22c55e;">Live RAG Engine</span>
      </div>
      <p style="margin:0;font-size:12.5px;color:var(--mut);">
        Ketik pesan simulasi pelanggan untuk menguji bagaimana Ming membalas pertanyaan menggunakan isi dokumen markdown Anda:
      </p>

      <div class="wa-sim-presets">
        <span style="font-size:11.5px;color:var(--mut);align-self:center;">Contoh Cepat:</span>
        <button class="wa-preset-btn" onclick="setSimText('Halo kak, apakah lowongan kerja di sini masih buka?')">Lowongan Kerja</button>
        <button class="wa-preset-btn" onclick="setSimText('Halo min, saya ingin konsultasi branding untuk bisnis Kue Ibu.')">Klien Kue Ibu</button>
        <button class="wa-preset-btn" onclick="setSimText('Halo, apa saja layanan yang disediakan oleh tim AI Office?')">Layanan AI Office</button>
      </div>

      <div class="wa-sim-wrap">
        <div style="display:flex;gap:8px;">
          <input type="text" id="sim-input" class="wa-input" placeholder="Tulis pesan pertanyaan pelanggan..." value="Halo kak, apakah lowongan kerja di sini masih buka?">
          <button id="btn-sim-send" onclick="runSimTest()" class="wa-btn wa-btn-primary" style="white-space:nowrap;">
            Kirim Uji Coba
          </button>
        </div>

        <div id="sim-result-box" style="display:none;background:rgba(0,0,0,0.2);border:1px solid var(--bd);border-radius:10px;padding:14px;">
          <div style="display:flex;justify-content:space-between;margin-bottom:8px;font-size:11.5px;color:var(--mut);">
            <span>Balasan WhatsApp Ming:</span>
            <span id="sim-referenced-docs" style="color:var(--ac);font-weight:600;"></span>
          </div>
          <div id="sim-bubble-output" class="wa-preview-bubble"></div>
        </div>
      </div>

      <div style="margin-top:auto;border-top:1px solid var(--bd);padding-top:12px;">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
          <span style="font-size:12.5px;font-weight:600;color:var(--fg);">Dokumen Markdown yang Diindeks:</span>
          <a href="/pengetahuan" style="font-size:11.5px;color:var(--ac);text-decoration:none;">+ Tambah Dokumen</a>
        </div>
        <div style="display:grid;grid-template-columns:repeat(auto-fill, minmax(200px, 1fr));gap:6px;">
          {docs_block}
        </div>
      </div>
    </div>
  </div>

  <!-- Bottom Card: Riwayat Percakapan Masuk (Leads / Chat Log) -->
  <div class="wa-card">
    <div class="wa-card-title">
      <span>Log Percakapan Masuk WhatsApp (CRM)</span>
      <span style="font-size:11.5px;color:var(--mut);font-weight:normal;">Otomatis diperbarui saat ada chat masuk</span>
    </div>
    <div style="overflow-x:auto;">
      <table class="wa-table">
        <thead>
          <tr>
            <th>Waktu</th>
            <th>Pengirim</th>
            <th>Pesan Masuk</th>
            <th>Balasan Agen</th>
            <th>Status</th>
          </tr>
        </thead>
        <tbody id="wa-chats-tbody">
          {table_content}
        </tbody>
      </table>
    </div>
  </div>
</div>
"""
    return WHATSAPP_CSS + body_html + WHATSAPP_JS
