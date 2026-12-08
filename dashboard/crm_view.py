"""Halaman Antarmuka CRM Rekrutmen untuk AI Office.
Menampilkan daftar kandidat/kontak WhatsApp terkait lowongan kerja (Luminous Cafe Gresik),
status penanganan (Inquiry, Handover to Human), dan kontrol mode balasan (AI Lin vs Manual Manusia).
"""
from __future__ import annotations

import html
from datetime import datetime
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from core.runtime import Runtime

CRM_CSS = r"""
<style>
/* CSS Variables & Scoping */
.crm-wrap {
  --crm-card: var(--card, #171e27);
  --crm-panel: var(--mc-panel, #0f141b);
  --crm-border: var(--bd, #26303c);
  --crm-fg: var(--fg, #e8edf3);
  --crm-mut: var(--mut, #93a0b0);
  --crm-accent: #2563eb;
  --crm-green: #10b981;
  --crm-amber: #f59e0b;
  --crm-red: #ef4444;
  --crm-bg-soft: rgba(255, 255, 255, 0.04);
  display: flex;
  flex-direction: column;
  gap: 20px;
  width: 100%;
  box-sizing: border-box;
}

@media (prefers-color-scheme: light) {
  :root:not([data-theme=dark]) .crm-wrap {
    --crm-card: #ffffff;
    --crm-panel: #f8fafc;
    --crm-border: #e2e8f0;
    --crm-fg: #0f172a;
    --crm-mut: #64748b;
    --crm-bg-soft: rgba(0, 0, 0, 0.04);
  }
}

.crm-header { display: flex; justify-content: space-between; align-items: flex-start; flex-wrap: wrap; gap: 14px; }
.crm-header h1 { margin: 0 0 6px 0; font-size: 24px; font-weight: 700; color: var(--crm-fg); }
.crm-header p { margin: 0; color: var(--crm-mut); font-size: 13px; max-width: 780px; line-height: 1.5; }

/* Stats Bar */
.crm-stats-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 14px; }
.crm-stat-card {
  background: var(--crm-card); border: 1px solid var(--crm-border); border-radius: 10px; padding: 14px 18px;
  display: flex; flex-direction: column; gap: 6px; box-shadow: 0 1px 3px rgba(0,0,0,0.06);
}
.crm-stat-title { font-size: 11.5px; text-transform: uppercase; letter-spacing: 0.5px; color: var(--crm-mut); font-weight: 600; }
.crm-stat-val { font-size: 26px; font-weight: 800; color: var(--crm-fg); line-height: 1.1; }
.crm-stat-sub { font-size: 11px; color: var(--crm-mut); }

/* Control & Filter Bar */
.crm-toolbar {
  background: var(--crm-card); border: 1px solid var(--crm-border); border-radius: 10px; padding: 12px 16px;
  display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px;
}
.crm-search-box {
  display: flex; align-items: center; gap: 8px; background: var(--crm-panel); border: 1px solid var(--crm-border);
  border-radius: 8px; padding: 8px 12px; flex: 1; min-width: 240px; max-width: 400px;
}
.crm-search-input {
  border: none !important; background: transparent !important; outline: none !important; color: var(--crm-fg) !important;
  font-size: 13px !important; width: 100% !important; padding: 0 !important;
}
.crm-filters { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; }

/* Filter Pill Buttons - Override global button CSS */
.crm-wrap button.crm-pill-btn {
  background: var(--crm-panel) !important;
  border: 1px solid var(--crm-border) !important;
  color: var(--crm-mut) !important;
  border-radius: 20px !important;
  padding: 5px 13px !important;
  font-size: 12px !important;
  font-weight: 500 !important;
  cursor: pointer !important;
  transition: all .15s ease !important;
  display: inline-flex !important;
  align-items: center !important;
  gap: 5px !important;
}
.crm-wrap button.crm-pill-btn:hover {
  color: var(--crm-fg) !important;
  border-color: var(--crm-accent) !important;
}
.crm-wrap button.crm-pill-btn.active {
  background: var(--crm-accent) !important;
  color: #ffffff !important;
  border-color: var(--crm-accent) !important;
  font-weight: 600 !important;
  box-shadow: 0 1px 4px rgba(37,99,235,0.3) !important;
}

/* CRM Card & Table with Responsive Horizontal Scroll */
.crm-card {
  background: var(--crm-card);
  border: 1px solid var(--crm-border);
  border-radius: 12px;
  overflow-x: auto;
  overflow-y: hidden;
  box-shadow: 0 1px 4px rgba(0,0,0,0.06);
  -webkit-overflow-scrolling: touch;
}
.crm-table {
  width: 100%;
  min-width: 920px;
  border-collapse: collapse;
  font-size: 13px;
  text-align: left;
}
.crm-table th {
  background: var(--crm-panel);
  color: var(--crm-mut);
  font-size: 11.5px;
  text-transform: uppercase;
  letter-spacing: 0.5px;
  padding: 12px 16px;
  border-bottom: 1px solid var(--crm-border);
  font-weight: 600;
  white-space: nowrap;
}
.crm-table td {
  padding: 13px 16px;
  border-bottom: 1px solid var(--crm-border);
  vertical-align: middle;
}
.crm-table tr:last-child td { border-bottom: none; }
.crm-table tr:hover { background: var(--crm-bg-soft); }

/* Candidate Avatar & Info */
.crm-user-box { display: flex; align-items: center; gap: 12px; }
.crm-avatar {
  width: 36px; height: 36px; border-radius: 50%; background: linear-gradient(135deg, #0ea5e9, #3b82f6);
  color: #ffffff; display: flex; align-items: center; justify-content: center; font-weight: 700;
  font-size: 13px; flex-shrink: 0; box-shadow: 0 2px 6px rgba(0,0,0,0.15);
}
.crm-user-name { font-weight: 600; color: var(--crm-fg); font-size: 13.5px; margin-bottom: 2px; }
.crm-user-phone { font-size: 11.5px; color: var(--crm-mut); display: inline-flex; align-items: center; gap: 6px; }
.crm-wa-link { color: #22c55e; text-decoration: none; font-weight: 600; font-size: 11px; }
.crm-wa-link:hover { text-decoration: underline; }

/* Status Dropdown Pill */
.crm-status-select {
  appearance: none;
  -webkit-appearance: none;
  padding: 6px 26px 6px 10px !important;
  border-radius: 6px !important;
  font-size: 12px !important;
  font-weight: 600 !important;
  cursor: pointer !important;
  outline: none !important;
  background-repeat: no-repeat !important;
  background-position: right 8px center !important;
  background-size: 10px 10px !important;
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%2394a3b8' stroke-width='2.5'%3E%3Cpath d='m6 9 6 6 6-6'/%3E%3C/svg%3E") !important;
}
.crm-status-select.inquiry {
  background-color: rgba(59, 130, 246, 0.12) !important;
  color: #3b82f6 !important;
  border: 1px solid rgba(59, 130, 246, 0.35) !important;
}
.crm-status-select.handover {
  background-color: rgba(245, 158, 11, 0.15) !important;
  color: #f59e0b !important;
  border: 1px solid rgba(245, 158, 11, 0.45) !important;
}

/* Position Select */
.crm-pos-select {
  background: var(--crm-panel) !important;
  border: 1px solid var(--crm-border) !important;
  color: var(--crm-fg) !important;
  border-radius: 6px !important;
  font-size: 12px !important;
  padding: 6px 8px !important;
  outline: none !important;
  cursor: pointer !important;
  width: 100% !important;
  max-width: 170px !important;
}
.crm-pos-select:focus { border-color: var(--crm-accent) !important; }

/* Mode Switch Button (AI vs Manual) */
.crm-wrap button.crm-mode-toggle {
  display: inline-flex !important;
  align-items: center !important;
  justify-content: space-between !important;
  gap: 8px !important;
  padding: 6px 12px !important;
  border-radius: 20px !important;
  font-size: 12px !important;
  font-weight: 600 !important;
  cursor: pointer !important;
  transition: all .15s ease !important;
  border: 1px solid !important;
  white-space: nowrap !important;
}
.crm-wrap button.mode-ai {
  background: rgba(16, 185, 129, 0.12) !important;
  color: #10b981 !important;
  border-color: rgba(16, 185, 129, 0.35) !important;
}
.crm-wrap button.mode-ai:hover {
  background: rgba(16, 185, 129, 0.22) !important;
  border-color: #10b981 !important;
}
.crm-wrap button.mode-manual {
  background: rgba(249, 115, 22, 0.12) !important;
  color: #f97316 !important;
  border-color: rgba(249, 115, 22, 0.4) !important;
}
.crm-wrap button.mode-manual:hover {
  background: rgba(249, 115, 22, 0.22) !important;
  border-color: #f97316 !important;
}
.crm-mode-dot {
  width: 7px; height: 7px; border-radius: 50%; display: inline-block;
}
.dot-ai { background: #10b981; box-shadow: 0 0 6px rgba(16, 185, 129, 0.8); }
.dot-manual { background: #f97316; box-shadow: 0 0 6px rgba(249, 115, 22, 0.8); }
.crm-mode-action {
  font-size: 10.5px; opacity: 0.8; font-weight: normal; margin-left: 4px;
}

/* Action Buttons */
.crm-wrap button.crm-action-btn,
.crm-wrap a.crm-action-btn {
  background: var(--crm-panel) !important;
  border: 1px solid var(--crm-border) !important;
  color: var(--crm-fg) !important;
  border-radius: 6px !important;
  padding: 6px 12px !important;
  font-size: 12px !important;
  font-weight: 500 !important;
  cursor: pointer !important;
  display: inline-flex !important;
  align-items: center !important;
  gap: 6px !important;
  transition: all .15s ease !important;
  text-decoration: none !important;
  white-space: nowrap !important;
}
.crm-wrap button.crm-action-btn:hover,
.crm-wrap a.crm-action-btn:hover {
  background: var(--crm-bg-soft) !important;
  border-color: var(--crm-accent) !important;
  color: var(--crm-accent) !important;
}

/* Chat Drawer / Modal */
.crm-modal-overlay {
  display: none; position: fixed; top: 0; left: 0; right: 0; bottom: 0;
  background: rgba(0,0,0,0.68); z-index: 2000; align-items: center; justify-content: center;
  backdrop-filter: blur(4px);
}
.crm-modal {
  background: var(--crm-card); border: 1px solid var(--crm-border); border-radius: 14px; width: 92%;
  max-width: 620px; max-height: 85vh; display: flex; flex-direction: column; overflow: hidden;
  box-shadow: 0 16px 40px rgba(0,0,0,0.5);
}
.crm-modal-head {
  padding: 16px 20px; border-bottom: 1px solid var(--crm-border); display: flex; align-items: center;
  justify-content: space-between; background: var(--crm-panel);
}
.crm-modal-head h3 { margin: 0; font-size: 16px; color: var(--crm-fg); }
.crm-modal-close {
  background: none !important; border: none !important; color: var(--crm-mut) !important;
  font-size: 22px !important; cursor: pointer !important; padding: 0 !important; line-height: 1 !important;
}
.crm-modal-close:hover { color: var(--crm-fg) !important; }
.crm-modal-body {
  padding: 18px 20px; overflow-y: auto; flex: 1; display: flex; flex-direction: column; gap: 12px;
  background: var(--crm-card); min-height: 240px;
}
.crm-chat-msg {
  display: flex; flex-direction: column; max-width: 82%; padding: 10px 14px; border-radius: 12px;
  font-size: 13px; line-height: 1.45; word-break: break-word;
}
.crm-msg-in {
  align-self: flex-start; background: var(--crm-panel); border: 1px solid var(--crm-border); color: var(--crm-fg);
  border-bottom-left-radius: 2px;
}
.crm-msg-out {
  align-self: flex-end; background: #0284c7; color: #ffffff; border-bottom-right-radius: 2px;
}
.crm-msg-meta { font-size: 10.5px; opacity: 0.8; margin-top: 4px; display: flex; justify-content: flex-end; gap: 6px; }

.crm-modal-foot {
  padding: 14px 20px; border-top: 1px solid var(--crm-border); background: var(--crm-panel);
  display: flex; flex-direction: column; gap: 10px;
}
.crm-reply-input {
  width: 100% !important; box-sizing: border-box !important; background: var(--crm-card) !important;
  border: 1px solid var(--crm-border) !important; border-radius: 8px !important; padding: 10px 12px !important;
  color: var(--crm-fg) !important; font-size: 13px !important; resize: none !important; min-height: 60px !important;
  outline: none !important;
}
.crm-reply-input:focus { border-color: var(--crm-accent) !important; }
.crm-foot-actions { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px; }

/* Toast */
.crm-toast {
  position: fixed; bottom: 24px; right: 24px; background: #1e293b; color: #f8fafc;
  padding: 12px 20px; border-radius: 8px; font-size: 13px; font-weight: 500;
  box-shadow: 0 6px 20px rgba(0,0,0,0.3); border: 1px solid #334155; display: none;
  z-index: 3000; transition: all .2s ease;
}
</style>
"""

CRM_JS = r"""
<script>
let currentFilter = 'all';
let currentSearch = '';
let activeJid = '';

function setFilter(type, btn) {
  currentFilter = type;
  document.querySelectorAll('.crm-pill-btn').forEach(b => b.classList.remove('active'));
  if (btn) btn.classList.add('active');
  applyFilters();
}

function handleSearch(val) {
  currentSearch = (val || '').toLowerCase().trim();
  applyFilters();
}

function applyFilters() {
  const rows = document.querySelectorAll('.crm-row');
  let visibleCount = 0;
  rows.forEach(row => {
    const status = row.getAttribute('data-status') || '';
    const mode = row.getAttribute('data-mode') || '';
    const text = (row.getAttribute('data-search') || '').toLowerCase();

    let matchFilter = true;
    if (currentFilter === 'inquiry' && status !== 'inquiry') matchFilter = false;
    if (currentFilter === 'handover' && status !== 'handover') matchFilter = false;
    if (currentFilter === 'mode_ai' && mode !== 'ai') matchFilter = false;
    if (currentFilter === 'mode_manual' && mode !== 'manual') matchFilter = false;

    let matchSearch = true;
    if (currentSearch && !text.includes(currentSearch)) matchSearch = false;

    if (matchFilter && matchSearch) {
      row.style.display = '';
      visibleCount++;
    } else {
      row.style.display = 'none';
    }
  });

  const emptyMsg = document.getElementById('crm-empty-state');
  if (emptyMsg) {
    emptyMsg.style.display = (visibleCount === 0) ? '' : 'none';
  }
}

function showToast(msg) {
  const t = document.getElementById('crm-toast');
  if (!t) return;
  t.textContent = msg;
  t.style.display = 'block';
  t.style.opacity = '1';
  setTimeout(() => {
    t.style.opacity = '0';
    setTimeout(() => { t.style.display = 'none'; }, 200);
  }, 2800);
}

async function toggleMode(remoteJid, targetMode) {
  try {
    const res = await fetch('/api/crm/contact/' + encodeURIComponent(remoteJid) + '/mode', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ mode: targetMode })
    });
    const d = await res.json();
    if (d.ok) {
      showToast(targetMode === 'manual' ? 'Mode diubah: Balas Manual oleh Manusia (AI dijeda)' : 'Mode diubah: AI Auto-Reply Aktif (Dijawab Lin)');
      setTimeout(() => { location.reload(); }, 500);
    } else {
      alert('Gagal mengubah mode: ' + (d.error || 'Unknown error'));
    }
  } catch (e) {
    alert('Error mengubah mode: ' + e);
  }
}

async function changeStatus(remoteJid, newStatus) {
  try {
    const res = await fetch('/api/crm/contact/' + encodeURIComponent(remoteJid) + '/status', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ status: newStatus })
    });
    const d = await res.json();
    if (d.ok) {
      showToast('Status berhasil diperbarui: ' + (newStatus === 'handover' ? 'Handover to Human' : 'Inquiry'));
      setTimeout(() => { location.reload(); }, 500);
    } else {
      alert('Gagal mengubah status: ' + (d.error || 'Unknown error'));
    }
  } catch (e) {
    alert('Error mengubah status: ' + e);
  }
}

async function updatePosition(remoteJid, pos) {
  try {
    const res = await fetch('/api/crm/contact/' + encodeURIComponent(remoteJid) + '/position', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ position: pos })
    });
    const d = await res.json();
    if (d.ok) {
      showToast('Posisi pelamar diperbarui: ' + (pos || 'Belum Ditentukan'));
      const row = document.querySelector(`.crm-row[data-jid="${remoteJid}"]`);
      if (row) {
        row.setAttribute('data-search', (row.getAttribute('data-search') + ' ' + pos).toLowerCase());
      }
    }
  } catch (e) {
    alert('Error update posisi: ' + e);
  }
}

async function openChatModal(remoteJid, name, phone) {
  activeJid = remoteJid;
  document.getElementById('modal-user-name').textContent = name;
  document.getElementById('modal-user-phone').textContent = phone;
  const container = document.getElementById('modal-chat-body');
  container.innerHTML = '<div style="color:var(--crm-mut);text-align:center;padding:30px;">Memuat riwayat chat...</div>';
  document.getElementById('crm-chat-modal').style.display = 'flex';

  try {
    const res = await fetch('/api/crm/contact/' + encodeURIComponent(remoteJid) + '/messages');
    const data = await res.json();
    if (!data.messages || data.messages.length === 0) {
      container.innerHTML = '<div style="color:var(--crm-mut);text-align:center;padding:30px;">Belum ada riwayat pesan percakapan.</div>';
      return;
    }

    let html = '';
    data.messages.forEach(m => {
      const inText = m.incoming_text || '';
      const outText = m.reply_text || '';
      const ts = m.ts ? new Date(m.ts * 1000).toLocaleTimeString([], {hour: '2-digit', minute:'2-digit'}) : '';
      const agentWho = m.agent === 'human' ? '👤 Tim/Human' : (m.agent ? '🤖 ' + m.agent.toUpperCase() : '🤖 AI');

      if (inText) {
        html += `
          <div class="crm-chat-msg crm-msg-in">
            <div>${escapeHtml(inText)}</div>
            <div class="crm-msg-meta"><span>${ts}</span></div>
          </div>
        `;
      }
      if (outText && !outText.startsWith('[DIABAIKAN')) {
        const isWaiting = outText.startsWith('[Menunggu balasan');
        const bgStyle = isWaiting ? 'background:rgba(245,158,11,0.15);color:#f59e0b;border:1px dashed #f59e0b;' : '';
        html += `
          <div class="crm-chat-msg crm-msg-out" style="${bgStyle}">
            <div>${escapeHtml(outText)}</div>
            <div class="crm-msg-meta">
              <span>${agentWho}</span>
              <span>&bull;</span>
              <span>${ts}</span>
            </div>
          </div>
        `;
      }
    });

    container.innerHTML = html;
    container.scrollTop = container.scrollHeight;
  } catch (e) {
    container.innerHTML = '<div style="color:#ef4444;text-align:center;padding:30px;">Gagal memuat pesan: ' + e + '</div>';
  }
}

function closeChatModal() {
  document.getElementById('crm-chat-modal').style.display = 'none';
  activeJid = '';
}

async function sendManualReply() {
  const textEl = document.getElementById('manual-reply-text');
  const text = (textEl.value || '').trim();
  if (!text) return alert('Silakan tulis pesan balasan terlebih dahulu');
  if (!activeJid) return alert('Kontak tidak aktif');

  const sendBtn = document.getElementById('btn-send-manual');
  sendBtn.disabled = true;
  sendBtn.textContent = 'Mengirim...';

  try {
    const res = await fetch('/api/crm/contact/' + encodeURIComponent(activeJid) + '/send-manual', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text: text })
    });
    const d = await res.json();
    if (d.ok) {
      textEl.value = '';
      showToast('Pesan balasan manual terkirim via WhatsApp!');
      openChatModal(activeJid, document.getElementById('modal-user-name').textContent, document.getElementById('modal-user-phone').textContent);
    } else {
      alert('Gagal mengirim pesan: ' + (d.error || 'Unknown error'));
    }
  } catch (e) {
    alert('Error mengirim pesan: ' + e);
  } finally {
    sendBtn.disabled = false;
    sendBtn.textContent = 'Kirim Balasan (WhatsApp)';
  }
}

function escapeHtml(str) {
  return (str || '').replace(/[&<>'"]/g, tag => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', "'": '&#39;', '"': '&quot;'
  }[tag] || tag));
}
</script>
"""

LUMINOUS_POSITIONS = [
    "Manajer Operasional",
    "HR",
    "Cook / Kitchen Crew",
    "Waiter / Waitress",
    "Checker",
    "Housekeeping",
    "Steward",
]


def render_crm_page(rt: Runtime) -> str:
    """Render halaman CRM Rekrutmen untuk kandidat/pelamar Luminous Cafe."""
    # Ambil semua kontak CRM
    contacts = rt.db.q("SELECT * FROM crm_contacts ORDER BY updated_at DESC")

    # Hitung KPI metrics
    total_contacts = len(contacts)
    inquiry_count = sum(1 for c in contacts if (c.get("status") or "inquiry") == "inquiry")
    handover_count = sum(1 for c in contacts if (c.get("status") or "") == "handover")
    ai_count = sum(1 for c in contacts if (c.get("reply_mode") or "ai") == "ai")
    manual_count = sum(1 for c in contacts if (c.get("reply_mode") or "") == "manual")

    rows_html = []
    for c in contacts:
        r_jid = c.get("remote_jid", "")
        phone = c.get("phone", "")
        name = c.get("name") or "Pelamar"
        status = c.get("status") or "inquiry"
        mode = c.get("reply_mode") or "ai"
        position = c.get("applied_position") or ""
        last_msg = c.get("last_message") or ""
        last_ts = c.get("last_ts") or c.get("updated_at") or 0

        # Waktu
        ts_str = datetime.fromtimestamp(last_ts).strftime("%d %b %H:%M") if last_ts else "-"

        # Inisial avatar
        initials = (name[:2] if len(name) >= 2 else name[:1]).upper() or "WA"

        # Nomor bersih untuk link wa.me
        clean_digits = "".join(ch for ch in phone if ch.isdigit())
        wa_url = f"https://wa.me/{clean_digits}" if clean_digits else "#"

        # Status Dropdown Pill tunggal yang bersih
        status_select_html = f"""
        <select class="crm-status-select {html.escape(status)}" onchange="changeStatus('{html.escape(r_jid)}', this.value)" title="Klik untuk ubah status penanganan">
          <option value="inquiry" {"selected" if status == "inquiry" else ""}>ℹ️ Inquiry</option>
          <option value="handover" {"selected" if status == "handover" else ""}>👤 Handover to Human</option>
        </select>
        """

        # Mode Button (AI vs Manual)
        if mode == "ai":
            mode_btn_html = f"""
            <button class="crm-mode-toggle mode-ai" onclick="toggleMode('{html.escape(r_jid)}', 'manual')" title="Klik untuk alihkan ke Balas Manual">
              <span class="crm-mode-dot dot-ai"></span>
              <span>🤖 AI (Lin) Aktif</span>
              <span class="crm-mode-action">&bull; Ganti Manual &rarr;</span>
            </button>
            """
        else:
            mode_btn_html = f"""
            <button class="crm-mode-toggle mode-manual" onclick="toggleMode('{html.escape(r_jid)}', 'ai')" title="Klik untuk aktifkan Auto-Reply AI">
              <span class="crm-mode-dot dot-manual"></span>
              <span>👤 Manual (Human)</span>
              <span class="crm-mode-action">&bull; Aktifkan AI &rarr;</span>
            </button>
            """

        # Posisi Dropdown
        pos_options = ['<option value="">-- Belum Ditentukan --</option>']
        for p in LUMINOUS_POSITIONS:
            sel = "selected" if position == p else ""
            pos_options.append(f'<option value="{html.escape(p)}" {sel}>{html.escape(p)}</option>')
        pos_select_html = f"""
        <select class="crm-pos-select" onchange="updatePosition('{html.escape(r_jid)}', this.value)" title="Pilih posisi yang dilamar">
          {"".join(pos_options)}
        </select>
        """

        search_corpus = f"{name} {phone} {position} {status} {mode} {last_msg}"

        rows_html.append(f"""
        <tr class="crm-row" data-jid="{html.escape(r_jid)}" data-status="{html.escape(status)}" data-mode="{html.escape(mode)}" data-search="{html.escape(search_corpus)}">
          <td>
            <div class="crm-user-box">
              <div class="crm-avatar">{html.escape(initials)}</div>
              <div>
                <div class="crm-user-name">{html.escape(name)}</div>
                <div class="crm-user-phone">
                  <span>{html.escape(phone)}</span>
                  <span>&bull;</span>
                  <a href="{html.escape(wa_url)}" target="_blank" class="crm-wa-link" title="Buka WhatsApp Web">Chat WA ↗</a>
                </div>
              </div>
            </div>
          </td>
          <td>
            {pos_select_html}
          </td>
          <td>
            {status_select_html}
          </td>
          <td>
            {mode_btn_html}
          </td>
          <td style="max-width:240px;color:var(--crm-mut);">
            <div style="font-size:12.5px;color:var(--crm-fg);overflow:hidden;text-overflow:ellipsis;white-space:nowrap;" title="{html.escape(last_msg)}">
              {html.escape(last_msg or '-')}
            </div>
            <div style="font-size:11px;color:var(--crm-mut);margin-top:2px;">{ts_str}</div>
          </td>
          <td style="text-align:right;">
            <button class="crm-action-btn" onclick="openChatModal('{html.escape(r_jid)}', '{html.escape(name)}', '{html.escape(phone)}')" title="Lihat Riwayat & Balas">
              💬 Riwayat Chat
            </button>
          </td>
        </tr>
        """)

    table_rows = "\n".join(rows_html) if rows_html else """
      <tr id="crm-empty-state"><td colspan="6" style="text-align:center;padding:36px;color:var(--crm-mut);">
        Belum ada kandidat/percakapan lowongan kerja terdata. Percakapan WhatsApp yang dijawab oleh Lin akan otomatis muncul di sini.
      </td></tr>
    """

    body_html = f"""
{CRM_CSS}
<div class="crm-wrap">
  <div class="crm-header">
    <div>
      <h1>CRM Rekrutmen & Pelamar (Luminous Cafe)</h1>
      <p>Manajemen kandidat lowongan kerja masuk dari WhatsApp. Monitor status penanganan (<strong>Inquiry</strong> & <strong>Handover to Human</strong>), periksa riwayat chat, dan kontrol nomor yang dibalas otomatis oleh <strong>Lin (AI)</strong> atau ditangani manual oleh manusia.</p>
    </div>
    <div style="display:flex;gap:8px;">
      <a href="/whatsapp" class="crm-action-btn">
        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z"></path></svg>
        WhatsApp Bridge
      </a>
      <button onclick="location.reload()" class="crm-action-btn" title="Muat Ulang Data">
        🔄 Refresh
      </button>
    </div>
  </div>

  <!-- KPI Stats -->
  <div class="crm-stats-grid">
    <div class="crm-stat-card">
      <div class="crm-stat-title">Total Kandidat</div>
      <div class="crm-stat-val">{total_contacts}</div>
      <div class="crm-stat-sub">Terfilter job-related</div>
    </div>
    <div class="crm-stat-card">
      <div class="crm-stat-title">Status: Inquiry</div>
      <div class="crm-stat-val" style="color:#3b82f6;">{inquiry_count}</div>
      <div class="crm-stat-sub">Tahap awal / tanya info</div>
    </div>
    <div class="crm-stat-card">
      <div class="crm-stat-title">Handover to Human</div>
      <div class="crm-stat-val" style="color:#f59e0b;">{handover_count}</div>
      <div class="crm-stat-sub">Butuh tindakan admin/tim</div>
    </div>
    <div class="crm-stat-card">
      <div class="crm-stat-title">Auto-Reply (Lin)</div>
      <div class="crm-stat-val" style="color:#10b981;">{ai_count}</div>
      <div class="crm-stat-sub">Dibalas otomatis AI</div>
    </div>
    <div class="crm-stat-card">
      <div class="crm-stat-title">Balas Manual (Human)</div>
      <div class="crm-stat-val" style="color:#f97316;">{manual_count}</div>
      <div class="crm-stat-sub">AI dijeda / manual tim</div>
    </div>
  </div>

  <!-- Toolbar & Filters -->
  <div class="crm-toolbar">
    <div class="crm-search-box">
      <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" style="color:var(--crm-mut);"><circle cx="11" cy="11" r="8"></circle><line x1="21" y1="21" x2="16.65" y2="16.65"></line></svg>
      <input type="text" class="crm-search-input" placeholder="Cari nama, nomor WA, atau posisi..." oninput="handleSearch(this.value)">
    </div>
    <div class="crm-filters">
      <span style="font-size:12px;color:var(--crm-mut);margin-right:4px;">Filter:</span>
      <button class="crm-pill-btn active" onclick="setFilter('all', this)">Semua ({total_contacts})</button>
      <button class="crm-pill-btn" onclick="setFilter('inquiry', this)">Inquiry ({inquiry_count})</button>
      <button class="crm-pill-btn" onclick="setFilter('handover', this)">Handover ({handover_count})</button>
      <button class="crm-pill-btn" onclick="setFilter('mode_ai', this)">🤖 AI ({ai_count})</button>
      <button class="crm-pill-btn" onclick="setFilter('mode_manual', this)">👤 Manual ({manual_count})</button>
    </div>
  </div>

  <!-- CRM Table Card -->
  <div class="crm-card">
    <table class="crm-table">
      <thead>
        <tr>
          <th>Kandidat / Pelamar</th>
          <th>Posisi yang Dilamar</th>
          <th>Status Penanganan</th>
          <th>Mode Balasan (AI / Manual)</th>
          <th>Pesan Terakhir</th>
          <th style="text-align:right;">Aksi</th>
        </tr>
      </thead>
      <tbody>
        {table_rows}
      </tbody>
    </table>
  </div>
</div>

<!-- Modal Riwayat Chat & Balas Manual -->
<div id="crm-chat-modal" class="crm-modal-overlay" onclick="if(event.target===this) closeChatModal()">
  <div class="crm-modal">
    <div class="crm-modal-head">
      <div>
        <h3 id="modal-user-name">Nama Pelamar</h3>
        <span id="modal-user-phone" style="font-size:12px;color:var(--crm-mut);">+628...</span>
      </div>
      <button class="crm-modal-close" onclick="closeChatModal()">&times;</button>
    </div>
    <div id="modal-chat-body" class="crm-modal-body">
      <!-- Chat bubbles injected via JS -->
    </div>
    <div class="crm-modal-foot">
      <textarea id="manual-reply-text" class="crm-reply-input" placeholder="Tulis balasan manual untuk dikirim langsung ke WhatsApp kandidat ini..."></textarea>
      <div class="crm-foot-actions">
        <span style="font-size:11.5px;color:var(--crm-mut);">💡 Mengirim balasan manual akan terkirim via Baileys Bridge</span>
        <button id="btn-send-manual" class="crm-action-btn" style="background:var(--crm-accent) !important;color:#ffffff !important;border-color:var(--crm-accent) !important;font-weight:600 !important;" onclick="sendManualReply()">
          Kirim Balasan (WhatsApp)
        </button>
      </div>
    </div>
  </div>
</div>

<div id="crm-toast" class="crm-toast">Notifikasi</div>
{CRM_JS}
"""
    return body_html
