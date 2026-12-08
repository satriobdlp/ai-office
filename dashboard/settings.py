"""Halaman Pengaturan (Settings) & Manajemen Kredensial API Keys untuk AI Office.
Desain visual mengikuti standar Mission Control dengan sidebar navigasi sub-menu,
manajemen koneksi multi-provider, tes koneksi live, dan toggle switch aktif/inaktif.
"""
from __future__ import annotations

import html
import json
from typing import TYPE_CHECKING

from core import connections
from .nav import ICONS

if TYPE_CHECKING:
    from core.runtime import Runtime


SETTINGS_CSS = r"""
:root {
  --bg: #0f141b;
  --card: #171e27;
  --stagebg: #121820;
  --bd: #26303c;
  --fg: #e8edf3;
  --mut: #93a0b0;
  --ac: #2563eb;
  --ac-soft: rgba(37, 99, 235, 0.16);
  --ac-border: rgba(37, 99, 235, 0.45);
  --active-fg: #60a5fa;
  --ok: #22c55e;
  --warn: #d97706;
  --bad: #dc2626;
}

*, *::before, *::after {
  box-sizing: border-box;
}

html, body {
  margin: 0;
  padding: 0;
  background: var(--bg);
  color: var(--fg);
  font-family: Inter, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  height: 100%;
}

/* Settings Viewport & Layout */
.st-layout {
  display: flex;
  min-height: 100vh;
  width: 100%;
  background: var(--bg);
  color: var(--fg);
}

/* Sub-nav Left Sidebar - FIXED */
.st-subnav {
  width: 240px;
  min-width: 240px;
  position: fixed;
  top: 0;
  left: 0;
  height: 100vh;
  overflow-y: auto;
  z-index: 100;
  background: var(--card);
  border-right: 1px solid var(--bd);
  padding: 24px 16px;
  display: flex;
  flex-direction: column;
  gap: 20px;
  flex-shrink: 0;
}
.st-back {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  color: var(--mut);
  font-size: 11.5px;
  font-weight: 700;
  letter-spacing: 0.06em;
  text-decoration: none;
  text-transform: uppercase;
  transition: color 0.15s ease;
  margin-bottom: 8px;
}
.st-back:hover {
  color: var(--active-fg);
  text-decoration: none;
}
.st-nav-title {
  font-size: 22px;
  font-weight: 700;
  color: var(--fg);
  margin: 0 0 10px 0;
  letter-spacing: -0.02em;
}
.st-nav-group {
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.st-nav-header {
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.08em;
  color: var(--mut);
  text-transform: uppercase;
  padding: 8px 10px 4px 10px;
}
.st-nav-link {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 9px 12px;
  border-radius: 8px;
  font-size: 12px !important;
  font-weight: 500;
  color: var(--mut);
  text-decoration: none;
  border: 1px solid transparent;
  transition: all 0.15s ease;
}
.st-nav-link:hover {
  color: var(--fg);
  background: rgba(255, 255, 255, 0.05);
  text-decoration: none;
}
.st-nav-link.active {
  color: var(--active-fg);
  background: var(--ac-soft);
  border-color: var(--ac-border);
  font-weight: 600;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.12);
}
.st-nav-link .st-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  width: 19px;
  height: 19px;
  color: var(--mut);
}
.st-nav-link .st-icon svg {
  width: 19px !important;
  height: 19px !important;
  display: block;
}
.st-nav-link.active .st-icon {
  color: var(--active-fg);
}

/* Main Content Area */
.st-main {
  flex: 1;
  margin-left: 240px;
  min-height: 100vh;
  padding: 40px 48px;
  overflow-y: auto;
  background: var(--bg);
}
.st-header {
  margin-bottom: 28px;
}
.st-header h2 {
  font-size: 24px;
  font-weight: 700;
  color: var(--fg);
  margin: 0 0 6px 0;
  letter-spacing: -0.01em;
}
.st-header p {
  font-size: 14px;
  color: var(--mut);
  margin: 0;
  line-height: 1.5;
}

/* Card Container */
.st-card {
  background: var(--card);
  border: 1px solid var(--bd);
  border-radius: 12px;
  padding: 24px;
  max-width: 820px;
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.25);
}
.st-card-title {
  font-size: 16px;
  font-weight: 700;
  color: var(--fg);
  margin-bottom: 18px;
  letter-spacing: -0.01em;
}

/* Connection Items */
.st-conn-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin-bottom: 20px;
}
.st-conn-item {
  background: var(--stagebg);
  border: 1px solid var(--bd);
  border-radius: 10px;
  padding: 12px 18px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  transition: border-color 0.15s ease;
}
.st-conn-item:hover {
  border-color: var(--ac-border);
}
.st-conn-left {
  display: flex;
  align-items: center;
  gap: 14px;
  min-width: 0;
}
.st-conn-lock {
  width: 34px;
  height: 34px;
  border-radius: 8px;
  background: var(--card);
  border: 1px solid var(--bd);
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--mut);
  flex-shrink: 0;
}
.st-conn-details {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}
.st-conn-name {
  font-size: 14px;
  font-weight: 600;
  color: var(--fg);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.st-conn-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
}
.st-badge-status {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 12px;
  font-weight: 500;
}
.st-badge-status.active {
  color: var(--ok);
}
.st-badge-status.inactive {
  color: var(--mut);
}
.st-badge-prov {
  background: var(--card);
  border: 1px solid var(--bd);
  color: var(--mut);
  font-size: 11px;
  font-weight: 600;
  padding: 1px 7px;
  border-radius: 5px;
  letter-spacing: 0.04em;
  text-transform: uppercase;
}
.st-badge-idx {
  color: var(--mut);
  font-size: 11.5px;
  font-weight: 600;
}

/* Actions Right */
.st-conn-right {
  display: flex;
  align-items: center;
  gap: 16px;
  flex-shrink: 0;
}
.st-btn-edit {
  background: none;
  border: none;
  color: var(--mut);
  font-size: 13px;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 4px 6px;
  border-radius: 6px;
  transition: all 0.15s ease;
}
.st-btn-edit:hover {
  color: var(--active-fg);
  background: var(--ac-soft);
}
.st-btn-del {
  background: none;
  border: none;
  color: var(--bad);
  font-size: 13px;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 4px 6px;
  border-radius: 6px;
  transition: all 0.15s ease;
}
.st-btn-del:hover {
  color: #f87171;
  background: rgba(239, 68, 68, 0.1);
}

/* Modern iOS-style Toggle Switch */
.st-switch {
  position: relative;
  display: inline-block;
  width: 40px;
  height: 22px;
  margin: 0;
}
.st-switch input {
  opacity: 0;
  width: 0;
  height: 0;
}
.st-slider {
  position: absolute;
  cursor: pointer;
  top: 0; left: 0; right: 0; bottom: 0;
  background-color: var(--bd);
  transition: 0.2s cubic-bezier(0.4, 0, 0.2, 1);
  border-radius: 24px;
}
.st-slider:before {
  position: absolute;
  content: "";
  height: 16px;
  width: 16px;
  left: 3px;
  bottom: 3px;
  background-color: white;
  transition: 0.2s cubic-bezier(0.4, 0, 0.2, 1);
  border-radius: 50%;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.3);
}
.st-switch input:checked + .st-slider {
  background-color: var(--ok);
}
.st-switch input:checked + .st-slider:before {
  transform: translateX(18px);
}

/* Button Add */
.st-btn-add {
  background: var(--stagebg);
  border: 1px solid var(--bd);
  color: var(--fg);
  font-size: 13.5px;
  font-weight: 600;
  padding: 9px 18px;
  border-radius: 8px;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  transition: all 0.15s ease;
}
.st-btn-add:hover {
  background: var(--card);
  border-color: var(--ac);
  color: var(--active-fg);
}

/* Modal Overlay */
.st-modal-backdrop {
  position: fixed;
  top: 0; left: 0; right: 0; bottom: 0;
  background: rgba(0, 0, 0, 0.75);
  backdrop-filter: blur(4px);
  display: none;
  align-items: center;
  justify-content: center;
  z-index: 1000;
  padding: 16px;
}
.st-modal-backdrop.open {
  display: flex;
}
.st-modal {
  background: var(--card);
  border: 1px solid var(--bd);
  border-radius: 14px;
  width: 100%;
  max-width: 520px;
  padding: 26px;
  box-shadow: 0 20px 40px rgba(0, 0, 0, 0.6);
  box-sizing: border-box;
}
.st-modal-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 20px;
}
.st-modal-header h3 {
  margin: 0;
  font-size: 18px;
  font-weight: 700;
  color: var(--fg);
}
.st-modal-close {
  background: none;
  border: none;
  color: var(--mut);
  font-size: 20px;
  cursor: pointer;
  padding: 4px;
}
.st-modal-close:hover {
  color: var(--fg);
}
.st-form-group {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-bottom: 16px;
}
.st-form-label {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--mut);
}
.st-input, .st-select {
  background: var(--stagebg);
  border: 1px solid var(--bd);
  border-radius: 8px;
  color: var(--fg);
  padding: 10px 14px;
  font-size: 13.5px;
  font-family: inherit;
  outline: none;
  transition: border-color 0.15s ease;
  width: 100%;
  box-sizing: border-box;
}
.st-input:focus, .st-select:focus {
  border-color: var(--ac);
  box-shadow: 0 0 0 2px var(--ac-soft);
}
.st-key-wrapper {
  position: relative;
  display: flex;
  align-items: center;
}
.st-key-wrapper input {
  padding-right: 40px;
}
.st-eye-btn {
  position: absolute;
  right: 10px;
  background: none;
  border: none;
  color: var(--mut);
  cursor: pointer;
  padding: 4px;
  display: flex;
  align-items: center;
}
.st-eye-btn:hover {
  color: var(--fg);
}
.st-test-status {
  padding: 10px 14px;
  border-radius: 8px;
  font-size: 12.5px;
  margin-bottom: 16px;
  display: none;
  line-height: 1.4;
}
.st-test-status.success {
  display: block;
  background: rgba(34, 197, 94, 0.12);
  border: 1px solid rgba(34, 197, 94, 0.3);
  color: #4ade80;
}
.st-test-status.error {
  display: block;
  background: rgba(239, 68, 68, 0.12);
  border: 1px solid rgba(239, 68, 68, 0.3);
  color: #f87171;
}
.st-test-status.loading {
  display: block;
  background: var(--ac-soft);
  border: 1px solid var(--ac-border);
  color: var(--active-fg);
}
.st-modal-actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-top: 24px;
}
.st-btn-test {
  background: var(--stagebg);
  border: 1px solid var(--bd);
  color: var(--active-fg);
  font-size: 13px;
  font-weight: 600;
  padding: 9px 14px;
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.15s ease;
}
.st-btn-test:hover {
  background: var(--card);
  border-color: var(--ac);
}
.st-btn-save {
  background: var(--ac);
  border: 1px solid var(--ac);
  color: #ffffff;
  font-size: 13px;
  font-weight: 600;
  padding: 9px 18px;
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.15s ease;
}
.st-btn-save:hover {
  opacity: 0.9;
}
.st-btn-cancel {
  background: transparent;
  border: 1px solid var(--bd);
  color: var(--mut);
  font-size: 13px;
  padding: 9px 14px;
  border-radius: 8px;
  cursor: pointer;
}
.st-btn-cancel:hover {
  color: var(--fg);
  background: rgba(255, 255, 255, 0.04);
}

/* Quotas Table Styling */
.st-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
  color: var(--fg);
}
.st-table th {
  text-align: left;
  padding: 10px 12px;
  border-bottom: 1px solid var(--bd);
  color: var(--mut);
  font-size: 11.5px;
  text-transform: uppercase;
  letter-spacing: 0.05em;
}
.st-table td {
  padding: 12px;
  border-bottom: 1px solid var(--bd);
  vertical-align: middle;
}
.st-num {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  font-weight: 600;
}

@media (max-width: 768px) {
  .st-layout {
    flex-direction: column;
  }
  .st-subnav {
    position: static;
    height: auto;
    width: 100%;
    min-width: 100%;
    border-right: none;
    border-bottom: 1px solid var(--bd);
    padding: 16px;
  }
  .st-main {
    margin-left: 0;
    padding: 24px 16px;
  }
}
"""


SETTINGS_JS = r"""
<script>
let currentEditingId = null;

function openAddModal() {
  currentEditingId = null;
  document.getElementById('modal-title').textContent = 'Add Connection';
  document.getElementById('conn-name').value = '';
  document.getElementById('conn-provider').value = 'gemini';
  document.getElementById('conn-key').value = '';
  document.getElementById('conn-url').value = '';
  document.getElementById('conn-active').checked = true;
  hideStatus();
  updateUrlPlaceholder();
  document.getElementById('conn-modal').classList.add('open');
}

function openEditModal(id) {
  currentEditingId = id;
  document.getElementById('modal-title').textContent = 'Edit Connection';
  hideStatus();

  fetch('/api/connections/' + id)
    .then(r => r.json())
    .then(conn => {
      document.getElementById('conn-name').value = conn.name || '';
      document.getElementById('conn-provider').value = conn.provider || 'gemini';
      document.getElementById('conn-key').value = conn.api_key || '';
      document.getElementById('conn-url').value = conn.base_url || '';
      document.getElementById('conn-active').checked = !!conn.active;
      updateUrlPlaceholder();
      document.getElementById('conn-modal').classList.add('open');
    })
    .catch(err => alert('Failed to load connection: ' + err));
}

function closeModal() {
  document.getElementById('conn-modal').classList.remove('open');
  hideStatus();
}

function togglePasswordVisibility() {
  const inp = document.getElementById('conn-key');
  inp.type = inp.type === 'password' ? 'text' : 'password';
}

function updateUrlPlaceholder() {
  const prov = document.getElementById('conn-provider').value;
  const urlInp = document.getElementById('conn-url');
  if (prov === 'gemini') {
    urlInp.placeholder = 'https://generativelanguage.googleapis.com/v1beta/openai (Default)';
  } else if (prov === 'anthropic') {
    urlInp.placeholder = 'https://api.anthropic.com (Default)';
  } else if (prov === 'openai') {
    urlInp.placeholder = 'https://api.openai.com/v1 (Default)';
  } else if (prov === '9router') {
    urlInp.placeholder = 'http://localhost:20128/v1 (Default)';
  }
}

function showStatus(type, msg) {
  const el = document.getElementById('test-status');
  el.className = 'st-test-status ' + type;
  el.textContent = msg;
}

function hideStatus() {
  const el = document.getElementById('test-status');
  el.className = 'st-test-status';
  el.textContent = '';
}

async function testCurrentConnection() {
  const prov = document.getElementById('conn-provider').value;
  const key = document.getElementById('conn-key').value.trim();
  const url = document.getElementById('conn-url').value.trim();

  if (!key) {
    showStatus('error', 'Please enter an API Key first.');
    return;
  }

  showStatus('loading', 'Testing connection to ' + prov.toUpperCase() + '...');

  try {
    const res = await fetch('/api/connections/test', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({provider: prov, api_key: key, base_url: url})
    });
    const data = await res.json();
    if (data.ok) {
      showStatus('success', '✓ ' + data.message);
    } else {
      showStatus('error', '✗ ' + (data.error || 'Connection failed.'));
    }
  } catch (err) {
    showStatus('error', '✗ Network error: ' + err.message);
  }
}

async function saveConnection() {
  const name = document.getElementById('conn-name').value.trim();
  const provider = document.getElementById('conn-provider').value;
  const key = document.getElementById('conn-key').value.trim();
  const url = document.getElementById('conn-url').value.trim();
  const active = document.getElementById('conn-active').checked;

  if (!name) {
    alert('Please enter a connection name.');
    return;
  }
  if (!currentEditingId && !key) {
    alert('Please enter an API key.');
    return;
  }

  const payload = {name, provider, api_key: key, base_url: url, active};
  const urlEndpoint = currentEditingId ? ('/api/connections/' + currentEditingId) : '/api/connections';
  const method = currentEditingId ? 'PUT' : 'POST';

  try {
    const res = await fetch(urlEndpoint, {
      method: method,
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(payload)
    });
    const data = await res.json();
    if (res.ok) {
      closeModal();
      location.reload();
    } else {
      alert('Save failed: ' + (data.error || 'Unknown error'));
    }
  } catch (err) {
    alert('Save error: ' + err.message);
  }
}

async function toggleConnection(id) {
  try {
    const res = await fetch('/api/connections/' + id + '/toggle', {method: 'POST'});
    if (!res.ok) {
      alert('Failed to toggle connection.');
      location.reload();
    } else {
      location.reload();
    }
  } catch (err) {
    alert('Network error: ' + err.message);
  }
}

async function deleteConnection(id) {
  if (!confirm('Are you sure you want to delete this connection?')) return;
  try {
    const res = await fetch('/api/connections/' + id, {method: 'DELETE'});
    if (res.ok) {
      location.reload();
    } else {
      alert('Failed to delete connection.');
    }
  } catch (err) {
    alert('Network error: ' + err.message);
  }
}

async function savePassword() {
  const cur = document.getElementById('pw-current').value;
  const n1 = document.getElementById('pw-new1').value;
  const n2 = document.getElementById('pw-new2').value;
  if (!n1) { alert('New password cannot be empty.'); return; }
  if (n1 !== n2) { alert('New passwords do not match.'); return; }

  try {
    const res = await fetch('/api/settings/password', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({current: cur, new_password: n1})
    });
    const data = await res.json();
    if (res.ok) {
      alert('Password updated successfully!');
      location.reload();
    } else {
      alert('Error: ' + (data.error || 'Failed to update password.'));
    }
  } catch (err) {
    alert('Network error: ' + err.message);
  }
}
</script>
"""


def render_subnav(current_section: str = "credentials") -> str:
    """Renders the left sub-nav matching the user's Mission Control screenshot."""
    sec_pw_active = " active" if current_section == "password" else ""
    cred_api_active = " active" if current_section == "credentials" else ""
    quota_active = " active" if current_section == "quotas" else ""
    tg_active = " active" if current_section == "telegram" else ""

    lock_svg = ICONS.get("lock", "")
    key_svg = ICONS.get("key", "")
    chart_svg = ICONS.get("chart", "")
    tg_svg = (
        '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<line x1="22" y1="2" x2="11" y2="13"></line>'
        '<polygon points="22 2 15 22 11 13 2 9 22 2"></polygon>'
        '</svg>'
    )

    return f"""
    <aside class="st-subnav">
      <a href="/office" class="st-back">← BACK TO APP</a>
      <h1 class="st-nav-title">Settings</h1>

      <div class="st-nav-group">
        <div class="st-nav-header">SECURITY</div>
        <a href="/settings/password" class="st-nav-link{sec_pw_active}">
          <span class="st-icon">{lock_svg}</span> Password
        </a>
      </div>

      <div class="st-nav-group">
        <div class="st-nav-header">CREDENTIALS</div>
        <a href="/settings/credentials" class="st-nav-link{cred_api_active}">
          <span class="st-icon">{key_svg}</span> API Keys
        </a>
      </div>

      <div class="st-nav-group">
        <div class="st-nav-header">CHANNELS</div>
        <a href="/settings/telegram" class="st-nav-link{tg_active}">
          <span class="st-icon">{tg_svg}</span> Telegram Bot
        </a>
      </div>

      <div class="st-nav-group">
        <div class="st-nav-header">QUOTAS</div>
        <a href="/settings/quotas" class="st-nav-link{quota_active}">
          <span class="st-icon">{chart_svg}</span> Usage & Limits
        </a>
      </div>
    </aside>
    """


def render_credentials_page(rt: Runtime) -> str:
    """Renders the main Credentials (API Keys) view identical to the screenshot."""
    conns = connections.list_connections(rt.db)

    items_html = []
    lock_svg = (
        '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<rect x="3" y="11" width="18" height="11" rx="2" ry="2"></rect>'
        '<path d="M7 11V7a5 5 0 0 1 10 0v4"></path>'
        '</svg>'
    )
    edit_svg = (
        '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M12 20h9"></path>'
        '<path d="M16.5 3.5a2.121 2.121 0 0 1 3 3L7 19l-4 1 1-4L16.5 3.5z"></path>'
        '</svg>'
    )
    del_svg = (
        '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<polyline points="3 6 5 6 21 6"></polyline>'
        '<path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"></path>'
        '</svg>'
    )

    for idx, c in enumerate(conns, start=1):
        cid = c["id"]
        cname = html.escape(c["name"])
        prov = html.escape(c["provider"].upper())
        is_active = bool(c["active"])
        status_cls = "active" if is_active else "inactive"
        status_lbl = "active" if is_active else "inactive"
        checked = "checked" if is_active else ""

        items_html.append(f"""
        <div class="st-conn-item" data-id="{cid}">
          <div class="st-conn-left">
            <div class="st-conn-lock">{lock_svg}</div>
            <div class="st-conn-details">
              <div class="st-conn-name">{cname}</div>
              <div class="st-conn-meta">
                <span class="st-badge-status {status_cls}">● {status_lbl}</span>
                <span class="st-badge-prov">{prov}</span>
                <span class="st-badge-idx">#{idx}</span>
              </div>
            </div>
          </div>
          <div class="st-conn-right">
            <button class="st-btn-edit" onclick="openEditModal({cid})">
              {edit_svg} Edit
            </button>
            <button class="st-btn-del" onclick="deleteConnection({cid})">
              {del_svg} Delete
            </button>
            <label class="st-switch">
              <input type="checkbox" {checked} onchange="toggleConnection({cid})">
              <span class="st-slider"></span>
            </label>
          </div>
        </div>
        """)

    conn_list_content = "".join(items_html) if items_html else """
    <p style="color: #64748b; font-size: 13.5px; padding: 12px 0;">No active connections configured yet. Click <b>+ Add</b> to connect Google AI Studio or another model provider.</p>
    """

    subnav = render_subnav("credentials")

    return f"""
    <!doctype html>
    <html lang="en">
    <head>
      <meta charset="utf-8">
      <meta name="viewport" content="width=device-width,initial-scale=1">
      <title>Credentials - AI Office Settings</title>
      <style>{SETTINGS_CSS}</style>
    </head>
    <body>
      <div class="st-layout">
        {subnav}
        <main class="st-main">
          <div class="st-header">
            <h2>Credentials</h2>
            <p>Manage your master password and system security preferences.</p>
          </div>

          <div class="st-card">
            <div class="st-card-title">Connections</div>
            <div class="st-conn-list">
              {conn_list_content}
            </div>
            <button class="st-btn-add" onclick="openAddModal()">+ Add</button>
          </div>
        </main>
      </div>

      <!-- Add / Edit Modal -->
      <div id="conn-modal" class="st-modal-backdrop">
        <div class="st-modal">
          <div class="st-modal-header">
            <h3 id="modal-title">Add Connection</h3>
            <button class="st-modal-close" onclick="closeModal()">✕</button>
          </div>

          <div class="st-form-group">
            <label class="st-form-label">Connection Name</label>
            <input type="text" id="conn-name" class="st-input" placeholder="e.g. AI Studio satriodwi490">
          </div>

          <div class="st-form-group">
            <label class="st-form-label">Provider</label>
            <select id="conn-provider" class="st-select" onchange="updateUrlPlaceholder()">
              <option value="gemini">Google Gemini (AI Studio)</option>
              <option value="anthropic">Anthropic Claude</option>
              <option value="openai">OpenAI</option>
              <option value="9router">9Router</option>
            </select>
          </div>

          <div class="st-form-group">
            <label class="st-form-label">API Key</label>
            <div class="st-key-wrapper">
              <input type="password" id="conn-key" class="st-input" placeholder="Paste your API key here (AIzaSy...)">
              <button type="button" class="st-eye-btn" onclick="togglePasswordVisibility()" title="Toggle visibility">👁</button>
            </div>
          </div>

          <div class="st-form-group">
            <label class="st-form-label">Custom Base URL (Optional)</label>
            <input type="text" id="conn-url" class="st-input" placeholder="Leave empty for official default endpoint">
          </div>

          <div class="st-form-group" style="flex-direction: row; align-items: center; justify-content: space-between; margin-top: 10px;">
            <label class="st-form-label" style="margin: 0;">Set Active</label>
            <label class="st-switch">
              <input type="checkbox" id="conn-active" checked>
              <span class="st-slider"></span>
            </label>
          </div>

          <div id="test-status" class="st-test-status"></div>

          <div class="st-modal-actions">
            <button type="button" class="st-btn-test" onclick="testCurrentConnection()">Test Connection</button>
            <div style="display: flex; gap: 8px;">
              <button type="button" class="st-btn-cancel" onclick="closeModal()">Cancel</button>
              <button type="button" class="st-btn-save" onclick="saveConnection()">Save</button>
            </div>
          </div>
        </div>
      </div>

      {SETTINGS_JS}
    </body>
    </html>
    """


def render_password_page(rt: Runtime) -> str:
    """Renders the Password settings page."""
    subnav = render_subnav("password")
    return f"""
    <!doctype html>
    <html lang="en">
    <head>
      <meta charset="utf-8">
      <meta name="viewport" content="width=device-width,initial-scale=1">
      <title>Password - AI Office Settings</title>
      <style>{SETTINGS_CSS}</style>
    </head>
    <body>
      <div class="st-layout">
        {subnav}
        <main class="st-main">
          <div class="st-header">
            <h2>Master Password</h2>
            <p>Update your master authentication password for the AI Office dashboard.</p>
          </div>

          <div class="st-card" style="max-width: 520px;">
            <div class="st-card-title">Change Password</div>

            <div class="st-form-group">
              <label class="st-form-label">Current Password</label>
              <input type="password" id="pw-current" class="st-input" placeholder="Current master password">
            </div>

            <div class="st-form-group">
              <label class="st-form-label">New Password</label>
              <input type="password" id="pw-new1" class="st-input" placeholder="New master password">
            </div>

            <div class="st-form-group">
              <label class="st-form-label">Confirm New Password</label>
              <input type="password" id="pw-new2" class="st-input" placeholder="Repeat new master password">
            </div>

            <div style="margin-top: 20px;">
              <button class="st-btn-save" onclick="savePassword()">Update Password</button>
            </div>
          </div>
        </main>
      </div>
      {SETTINGS_JS}
    </body>
    </html>
    """


def render_quotas_page(rt: Runtime) -> str:
    """Renders the Usage & Limits token breakdown page."""
    subnav = render_subnav("quotas")

    # Ambil pemakaian token dari llm_usage
    totals = rt.db.q("SELECT sum(tin) as total_in, sum(tout) as total_out, count(*) as total_calls FROM llm_usage")[0]
    total_in = int(totals["total_in"] or 0)
    total_out = int(totals["total_out"] or 0)
    total_calls = int(totals["total_calls"] or 0)

    by_provider = rt.db.q("SELECT provider, sum(tin) as tin, sum(tout) as tout, count(*) as calls FROM llm_usage GROUP BY provider ORDER BY (tin+tout) DESC")
    by_agent = rt.db.q("SELECT agent, sum(tin) as tin, sum(tout) as tout, count(*) as calls FROM llm_usage GROUP BY agent ORDER BY (tin+tout) DESC LIMIT 10")

    prov_rows = "".join(f"""
      <tr>
        <td><b>{html.escape(r['provider'] or 'unknown')}</b></td>
        <td class="st-num">{int(r['calls']):,}</td>
        <td class="st-num">{int(r['tin'] or 0):,}</td>
        <td class="st-num">{int(r['tout'] or 0):,}</td>
        <td class="st-num">{int(r['tin'] or 0) + int(r['tout'] or 0):,}</td>
      </tr>
    """ for r in by_provider) or "<tr><td colspan='5' style='color:#64748b;'>No usage recorded yet.</td></tr>"

    agent_rows = "".join(f"""
      <tr>
        <td><b>{html.escape(rt.alias(r['agent']) or r['agent'])}</b></td>
        <td class="st-num">{int(r['calls']):,}</td>
        <td class="st-num">{int(r['tin'] or 0):,}</td>
        <td class="st-num">{int(r['tout'] or 0):,}</td>
        <td class="st-num">{int(r['tin'] or 0) + int(r['tout'] or 0):,}</td>
      </tr>
    """ for r in by_agent) or "<tr><td colspan='5' style='color:#64748b;'>No agent activity recorded yet.</td></tr>"

    return f"""
    <!doctype html>
    <html lang="en">
    <head>
      <meta charset="utf-8">
      <meta name="viewport" content="width=device-width,initial-scale=1">
      <title>Usage & Limits - AI Office Settings</title>
      <style>{SETTINGS_CSS}</style>
    </head>
    <body>
      <div class="st-layout">
        {subnav}
        <main class="st-main">
          <div class="st-header">
            <h2>Usage & Limits</h2>
            <p>Live token consumption and quota breakdown across AI models and agents.</p>
          </div>

          <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 16px; margin-bottom: 24px; max-width: 820px;">
            <div class="st-card" style="padding: 16px 20px;">
              <div style="font-size: 12px; color: var(--mut); font-weight: 600; text-transform: uppercase;">Total LLM Calls</div>
              <div style="font-size: 24px; font-weight: 700; color: var(--fg); margin-top: 6px;">{total_calls:,}</div>
            </div>
            <div class="st-card" style="padding: 16px 20px;">
              <div style="font-size: 12px; color: var(--mut); font-weight: 600; text-transform: uppercase;">Tokens In (Prompt)</div>
              <div style="font-size: 24px; font-weight: 700; color: var(--active-fg); margin-top: 6px;">{total_in:,}</div>
            </div>
            <div class="st-card" style="padding: 16px 20px;">
              <div style="font-size: 12px; color: var(--mut); font-weight: 600; text-transform: uppercase;">Tokens Out (Completion)</div>
              <div style="font-size: 24px; font-weight: 700; color: var(--ok); margin-top: 6px;">{total_out:,}</div>
            </div>
          </div>

          <div class="st-card" style="margin-bottom: 24px;">
            <div class="st-card-title">Token Usage by Provider</div>
            <table class="st-table">
              <thead>
                <tr>
                  <th>Provider</th>
                  <th>Calls</th>
                  <th>Prompt Tokens</th>
                  <th>Output Tokens</th>
                  <th>Total Tokens</th>
                </tr>
              </thead>
              <tbody>
                {prov_rows}
              </tbody>
            </table>
          </div>

          <div class="st-card">
            <div class="st-card-title">Top 10 Agents by Token Consumption</div>
            <table class="st-table">
              <thead>
                <tr>
                  <th>Agent</th>
                  <th>Calls</th>
                  <th>Prompt Tokens</th>
                  <th>Output Tokens</th>
                  <th>Total Tokens</th>
                </tr>
              </thead>
              <tbody>
                {agent_rows}
              </tbody>
            </table>
          </div>
        </main>
      </div>
      {SETTINGS_JS}
    </body>
    </html>
    """

TELEGRAM_PAGE_CSS = r"""
.st-alert {
  padding: 12px 16px;
  border-radius: 8px;
  font-size: 13px;
  font-weight: 500;
  margin-top: 16px;
  display: none;
}
.st-alert.success {
  background: rgba(34, 197, 94, 0.12);
  border: 1px solid rgba(34, 197, 94, 0.35);
  color: #4ade80;
}
.st-alert.error {
  background: rgba(239, 68, 68, 0.12);
  border: 1px solid rgba(239, 68, 68, 0.35);
  color: #f87171;
}
.guide-box {
  background: var(--stagebg);
  border: 1px solid var(--bd);
  border-radius: 10px;
  padding: 18px 20px;
  margin-bottom: 22px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.guide-step {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  font-size: 13px;
  line-height: 1.5;
  color: var(--fg);
}
.guide-num {
  width: 22px;
  height: 22px;
  border-radius: 50%;
  background: var(--card);
  border: 1px solid var(--bd);
  color: var(--active-fg);
  font-weight: 700;
  font-size: 11px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  margin-top: 1px;
}
"""

TELEGRAM_PAGE_JS = r"""
<script>
function toggleTokenVis() {
  const inp = document.getElementById('tg-token');
  const eye = document.getElementById('tg-token-eye');
  if (inp.type === 'password') {
    inp.type = 'text';
    eye.textContent = '🔒 Sembunyikan';
  } else {
    inp.type = 'password';
    eye.textContent = '👁 Lihat Token';
  }
}

async function saveTelegram() {
  const token = document.getElementById('tg-token').value.trim();
  const owner_chat_id = document.getElementById('tg-owner').value.trim();
  const coworker_chat_ids = document.getElementById('tg-coworkers').value.trim();
  const alertEl = document.getElementById('tg-alert');
  alertEl.style.display = 'none';

  if (!owner_chat_id) {
    alertEl.className = 'st-alert error';
    alertEl.textContent = 'Owner Chat ID wajib diisi.';
    alertEl.style.display = 'block';
    return;
  }

  try {
    const res = await fetch('/api/settings/telegram', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({token, owner_chat_id, coworker_chat_ids})
    });
    const data = await res.json();
    if (res.ok && data.ok) {
      alertEl.className = 'st-alert success';
      alertEl.textContent = '✓ ' + (data.message || 'Pengaturan Telegram multi-user berhasil disimpan!');
      alertEl.style.display = 'block';
      setTimeout(() => location.reload(), 1500);
    } else {
      alertEl.className = 'st-alert error';
      alertEl.textContent = 'Gagal: ' + (data.error || data.warning || 'Terjadi kesalahan.');
      alertEl.style.display = 'block';
    }
  } catch (err) {
    alertEl.className = 'st-alert error';
    alertEl.textContent = 'Error: ' + err.message;
    alertEl.style.display = 'block';
  }
}

async function testTelegram() {
  const token = document.getElementById('tg-token').value.trim();
  const owner_chat_id = document.getElementById('tg-owner').value.trim();
  const coworker_chat_ids = document.getElementById('tg-coworkers').value.trim();
  const alertEl = document.getElementById('tg-alert');
  alertEl.style.display = 'none';

  if (!token) {
    alertEl.className = 'st-alert error';
    alertEl.textContent = 'Silakan masukkan Bot Token terlebih dahulu.';
    alertEl.style.display = 'block';
    return;
  }
  if (!owner_chat_id) {
    alertEl.className = 'st-alert error';
    alertEl.textContent = 'Silakan masukkan Owner Chat ID Anda terlebih dahulu.';
    alertEl.style.display = 'block';
    return;
  }

  const btn = document.getElementById('btn-test-tg');
  const orig = btn.textContent;
  btn.disabled = true;
  btn.textContent = 'Mengirim uji coba...';

  try {
    const res = await fetch('/api/settings/telegram/test', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({token, owner_chat_id, coworker_chat_ids})
    });
    const data = await res.json();
    if (res.ok && data.ok) {
      alertEl.className = 'st-alert success';
      alertEl.textContent = '✓ ' + (data.message || 'Pesan uji coba berhasil dikirim!');
      alertEl.style.display = 'block';
    } else {
      alertEl.className = 'st-alert error';
      alertEl.textContent = 'Gagal: ' + (data.error || 'Terjadi kesalahan.');
      alertEl.style.display = 'block';
    }
  } catch (err) {
    alertEl.className = 'st-alert error';
    alertEl.textContent = 'Error: ' + err.message;
    alertEl.style.display = 'block';
  } finally {
    btn.disabled = false;
    btn.textContent = orig;
  }
}
</script>
"""

def render_telegram_page(rt: Runtime) -> str:
    """Renders the Telegram Bot settings and testing page with Multi-User support."""
    import html
    import os
    import re
    subnav = render_subnav("telegram")

    cur_token = (rt.agents[rt.orchestrator].cfg.telegram_token if rt.orchestrator in rt.agents else "") or os.environ.get("TELEGRAM_TOKEN_NATA", "")
    cur_allowed_list = (rt.agents[rt.orchestrator].cfg.allowed_chat_ids if rt.orchestrator in rt.agents else []) or [
        int(x) for x in re.split(r"[,\s]+", os.environ.get("TELEGRAM_ALLOWED_IDS", "")) if x.lstrip("-").isdigit()
    ]
    cur_owner_id = str(rt.owner_chat_id or (cur_allowed_list[0] if cur_allowed_list else ""))
    cur_coworkers_list = [x for x in cur_allowed_list if str(x) != cur_owner_id]
    cur_coworkers = ", ".join(str(x) for x in cur_coworkers_list)

    is_active = bool(cur_token)

    if is_active:
        status_badge = (
            '<span style="background:rgba(34,197,94,0.15);border:1px solid rgba(34,197,94,0.4);'
            'color:#4ade80;font-size:12px;font-weight:600;padding:4px 12px;border-radius:99px;'
            'display:inline-flex;align-items:center;gap:6px;">'
            '<span style="width:7px;height:7px;border-radius:50%;background:#22c55e;"></span>'
            'Terkonfigurasi &amp; Aktif</span>'
        )
    else:
        status_badge = (
            '<span style="background:rgba(148,163,184,0.15);border:1px solid rgba(148,163,184,0.3);'
            'color:#94a3b8;font-size:12px;font-weight:600;padding:4px 12px;border-radius:99px;'
            'display:inline-flex;align-items:center;gap:6px;">'
            '<span style="width:7px;height:7px;border-radius:50%;background:#64748b;"></span>'
            'Belum Dikonfigurasi</span>'
        )

    return f"""
    <!doctype html>
    <html lang="id">
    <head>
      <meta charset="utf-8">
      <meta name="viewport" content="width=device-width,initial-scale=1">
      <title>Telegram Bot - AI Office Settings</title>
      <style>
        {SETTINGS_CSS}
        {TELEGRAM_PAGE_CSS}
      </style>
    </head>
    <body>
      <div class="st-layout">
        {subnav}
        <main class="st-main">
          <div class="st-header" style="display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:12px;">
            <div>
              <h2>Telegram Bot &amp; Multi-User Scheme</h2>
              <p>Sambungkan bot Telegram untuk tim Anda. Rekan tim dapat langsung menugaskan tugas ke Ming, sementara laporan rapat harian hanya dikirimkan ke Owner.</p>
            </div>
            <div>{status_badge}</div>
          </div>

          <!-- Guide Card -->
          <div class="st-card" style="max-width: 720px; margin-bottom: 24px;">
            <div class="st-card-title" style="display:flex;align-items:center;gap:8px;">
              <span>💡 Panduan Multi-User Telegram</span>
            </div>
            <div class="guide-box" style="margin-bottom:0;">
              <div class="guide-step">
                <span class="guide-num">1</span>
                <div>
                  <b>Hubungkan ke Ming:</b> Seluruh rekan tim berkomunikasi dengan <b>Ming (Creative Orchestrator)</b> lewat 1 bot Telegram yang sama. Sesi percakapan tiap rekan tim terisolasi secara privat.
                </div>
              </div>
              <div class="guide-step">
                <span class="guide-num">2</span>
                <div>
                  <b>Hak Akses Owner vs Rekan Tim:</b> Laporan rapat harian dan perintah <code>/rapat</code> hanya tersedia untuk Owner. Rekan tim menerima notifikasi ketika tugas membutuhkan persetujuan manusia.
                </div>
              </div>
              <div class="guide-step">
                <span class="guide-num">3</span>
                <div>
                  <b>Daftarkan Rekan Tim:</b> Minta rekan tim membuka <a href="https://t.me/userinfobot" target="_blank" style="color:#60a5fa;text-decoration:underline;">@userinfobot</a> di Telegram, lalu salin angka <b>Id</b> mereka ke kolom <b>Coworker Chat IDs</b> di bawah.
                </div>
              </div>
            </div>
          </div>

          <!-- Configuration Form Card -->
          <div class="st-card" style="max-width: 720px;">
            <div class="st-card-title">Konfigurasi Hak Akses Telegram</div>

            <div class="st-form-group">
              <label class="st-form-label" style="display:flex;justify-content:space-between;align-items:center;">
                <span>TELEGRAM BOT TOKEN</span>
                <span id="tg-token-eye" onclick="toggleTokenVis()" style="color:#60a5fa;cursor:pointer;font-size:11.5px;font-weight:500;">👁 Lihat Token</span>
              </label>
              <input type="password" id="tg-token" class="st-input" placeholder="misal: 7123456789:AAFlkjw9e8u23abc..." value="{html.escape(cur_token)}" style="font-family:ui-monospace,monospace;">
              <small style="color:#64748b;font-size:11.5px;margin-top:3px;">Token rahasia bot dari @BotFather.</small>
            </div>

            <div class="st-form-group" style="margin-top:16px;">
              <label class="st-form-label" style="color:#60a5fa;">👑 OWNER CHAT ID (SUPERADMIN)</label>
              <input type="text" id="tg-owner" class="st-input" placeholder="misal: 1959298207" value="{html.escape(cur_owner_id)}" style="font-family:ui-monospace,monospace;border-color:#2563eb;">
              <small style="color:#94a3b8;font-size:11.5px;margin-top:3px;">Chat ID Anda sebagai pemilik utama. Menerima briefing harian (Rapat Pagi/Malam) dan berhak menjalankan perintah <code>/rapat</code>.</small>
            </div>

            <div class="st-form-group" style="margin-top:16px;">
              <label class="st-form-label">👥 COWORKER CHAT IDS (REKAN TIM)</label>
              <input type="text" id="tg-coworkers" class="st-input" placeholder="misal: 123456789, 987654321" value="{html.escape(cur_coworkers)}" style="font-family:ui-monospace,monospace;">
              <small style="color:#64748b;font-size:11.5px;margin-top:3px;">Daftar Chat ID rekan tim yang diizinkan chat dengan Ming &amp; menerima notifikasi persetujuan (pisahkan dengan koma jika lebih dari 1).</small>
            </div>

            <div style="display:flex;gap:12px;margin-top:24px;flex-wrap:wrap;">
              <button class="st-btn-save" onclick="saveTelegram()">Simpan Pengaturan</button>
              <button id="btn-test-tg" class="st-btn-test" onclick="testTelegram()">🧪 Kirim Pesan Uji Coba</button>
            </div>

            <div id="tg-alert" class="st-alert"></div>
          </div>
        </main>
      </div>

      {TELEGRAM_PAGE_JS}
    </body>
    </html>
    """
