"""Navigation sidebar module inspired by Mission Control.
Provides persistent, accessible left-sidebar navigation across all views (Dashboard & 3D Office).
"""
from __future__ import annotations

import html

# Icons as crisp inline SVG strings
ICONS = {
    "logo": (
        '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">'
        '<polygon points="12 2 2 7 12 12 22 7 12 2"></polygon>'
        '<polyline points="2 17 12 22 22 17"></polyline>'
        '<polyline points="2 12 12 17 22 12"></polyline>'
        '</svg>'
    ),
    "menu": (
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<line x1="3" y1="12" x2="21" y2="12"></line>'
        '<line x1="3" y1="6" x2="21" y2="6"></line>'
        '<line x1="3" y1="18" x2="21" y2="18"></line>'
        '</svg>'
    ),
    "sidebar_open": (
        '<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">'
        '<polyline points="4 7 9 12 4 17"></polyline>'
        '<line x1="13" y1="7" x2="20" y2="7"></line>'
        '<line x1="13" y1="12" x2="20" y2="12"></line>'
        '<line x1="13" y1="17" x2="20" y2="17"></line>'
        '</svg>'
    ),
    "sidebar_close": (
        '<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">'
        '<line x1="4" y1="7" x2="11" y2="7"></line>'
        '<line x1="4" y1="12" x2="11" y2="12"></line>'
        '<line x1="4" y1="17" x2="11" y2="17"></line>'
        '<polyline points="20 7 15 12 20 17"></polyline>'
        '</svg>'
    ),
    "office": (
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M3 21h18"></path>'
        '<path d="M5 21V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2v16"></path>'
        '<path d="M9 9h1"></path><path d="M14 9h1"></path>'
        '<path d="M9 13h1"></path><path d="M14 13h1"></path>'
        '<path d="M9 17h1"></path><path d="M14 17h1"></path>'
        '</svg>'
    ),
    "board": (
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<rect x="3" y="3" width="18" height="18" rx="2"></rect>'
        '<path d="M9 3v18"></path><path d="M15 3v18"></path>'
        '</svg>'
    ),
    "team": (
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"></path>'
        '<circle cx="9" cy="7" r="4"></circle>'
        '<path d="M23 21v-2a4 4 0 0 0-3-3.87"></path>'
        '<path d="M16 3.13a4 4 0 0 1 0 7.75"></path>'
        '</svg>'
    ),
    "cases": (
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<rect x="3" y="4" width="18" height="18" rx="2" ry="2"></rect>'
        '<line x1="16" y1="2" x2="16" y2="6"></line>'
        '<line x1="8" y1="2" x2="8" y2="6"></line>'
        '<line x1="3" y1="10" x2="21" y2="10"></line>'
        '<path d="m9 16 2 2 4-4"></path>'
        '</svg>'
    ),
    "approvals": (
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"></path>'
        '<path d="m9 12 2 2 4-4"></path>'
        '</svg>'
    ),
    "knowledge": (
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"></path>'
        '<path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"></path>'
        '<line x1="9" y1="6" x2="16" y2="6"></line>'
        '<line x1="9" y1="10" x2="14" y2="10"></line>'
        '</svg>'
    ),
    "audit": (
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<polyline points="4 17 10 11 4 5"></polyline>'
        '<line x1="12" y1="19" x2="20" y2="19"></line>'
        '</svg>'
    ),
    "logout": (
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"></path>'
        '<polyline points="16 17 21 12 16 7"></polyline>'
        '<line x1="21" y1="12" x2="9" y2="12"></line>'
        '</svg>'
    ),
    "login": (
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M15 3h4a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-4"></path>'
        '<polyline points="10 17 15 12 10 7"></polyline>'
        '<line x1="15" y1="12" x2="3" y2="12"></line>'
        '</svg>'
    ),
    "whatsapp": (
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z"></path>'
        '</svg>'
    ),
    "crm": (
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"></path>'
        '<circle cx="9" cy="7" r="4"></circle>'
        '<polyline points="16 11 18 13 22 9"></polyline>'
        '</svg>'
    ),
    "bell": (
        '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"></path>'
        '<path d="M13.73 21a2 2 0 0 1-3.46 0"></path>'
        '</svg>'
    ),
    "settings": (
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<circle cx="12" cy="12" r="3"></circle>'
        '<path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z"></path>'
        '</svg>'
    ),
    "key": (
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<circle cx="8" cy="15" r="4"></circle>'
        '<line x1="10.85" y1="12.15" x2="19" y2="4"></line>'
        '<line x1="18" y1="5" x2="20" y2="7"></line>'
        '<line x1="15" y1="8" x2="17" y2="10"></line>'
        '</svg>'
    ),
    "lock": (
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<rect x="3" y="11" width="18" height="11" rx="2" ry="2"></rect>'
        '<path d="M7 11V7a5 5 0 0 1 10 0v4"></path>'
        '</svg>'
    ),
    "chart": (
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<line x1="18" y1="20" x2="18" y2="10"></line>'
        '<line x1="12" y1="20" x2="12" y2="4"></line>'
        '<line x1="6" y1="20" x2="6" y2="14"></line>'
        '</svg>'
    ),
    "artifact": (
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path>'
        '<polyline points="14 2 14 8 20 8"></polyline>'
        '<line x1="16" y1="13" x2="8" y2="13"></line>'
        '<line x1="16" y1="17" x2="8" y2="17"></line>'
        '<polyline points="10 9 9 9 8 9"></polyline>'
        '</svg>'
    ),
}

SIDEBAR_CSS = r"""
:root {
  --mc-bg: var(--card, #171e27);
  --mc-panel: var(--bg, #0f141b);
  --mc-border: var(--bd, #26303c);
  --mc-accent: var(--ac, #2563eb);
  --mc-accent-soft: rgba(37, 99, 235, 0.16);
  --mc-accent-border: rgba(37, 99, 235, 0.45);
  --mc-fg: var(--fg, #e8edf3);
  --mc-muted: var(--mut, #93a0b0);
  --mc-hover: rgba(255, 255, 255, 0.05);
  --mc-active-fg: #60a5fa;
  --mc-sb-width: 230px;
  --mc-sb-collapsed: 64px;
}

@media (prefers-color-scheme: light) {
  :root:not([data-theme=dark]) {
    --mc-bg: var(--card, #ffffff);
    --mc-panel: var(--bg, #eef2f6);
    --mc-border: var(--bd, #e3e8ee);
    --mc-accent: var(--ac, #2563eb);
    --mc-accent-soft: rgba(37, 99, 235, 0.1);
    --mc-accent-border: rgba(37, 99, 235, 0.35);
    --mc-fg: var(--fg, #141a22);
    --mc-muted: var(--mut, #6b7684);
    --mc-hover: rgba(0, 0, 0, 0.04);
    --mc-active-fg: #1d4ed8;
  }
}

/* App Shell Structure */
.mc-shell {
  display: flex;
  min-height: 100vh;
  width: 100%;
  background: var(--bg);
}

/* Persistent Left Sidebar */
.mc-sidebar {
  width: var(--mc-sb-width);
  min-width: var(--mc-sb-width);
  background: var(--mc-bg);
  border-right: 1px solid var(--mc-border);
  display: flex;
  flex-direction: column;
  color: var(--mc-fg);
  position: fixed;
  top: 0;
  left: 0;
  height: 100vh;
  z-index: 100;
  user-select: none;
  box-sizing: border-box;
  transition: width 0.2s cubic-bezier(0.4, 0, 0.2, 1), min-width 0.2s cubic-bezier(0.4, 0, 0.2, 1), box-shadow 0.2s ease;
  font-family: Inter, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  overflow-x: hidden;
}

/* Collapsed Sidebar */
body.mc-collapsed:not(.mc-hover-expanded) .mc-sidebar {
  width: var(--mc-sb-collapsed);
  min-width: var(--mc-sb-collapsed);
}

/* Hover-expanded elevation effect (covers content without pushing) */
body.mc-collapsed.mc-hover-expanded .mc-sidebar {
  width: var(--mc-sb-width);
  min-width: var(--mc-sb-width);
  box-shadow: 4px 0 28px rgba(0, 0, 0, 0.42);
  z-index: 500;
}

/* Sidebar Brand Header */
.mc-brand {
  height: 60px;
  box-sizing: border-box;
  display: flex;
  align-items: center;
  padding: 0 16px;
  border-bottom: 1px solid var(--mc-border);
  position: relative;
  overflow: hidden;
}
.mc-brand-left {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
  text-decoration: none;
  color: inherit;
  opacity: 1;
  transition: opacity 0.15s ease;
  white-space: nowrap;
}
.mc-brand-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  width: 19px;
  height: 19px;
  color: var(--mc-accent);
}
.mc-brand-title {
  font-family: inherit;
  font-size: 15px;
  font-weight: 700;
  letter-spacing: -0.01em;
  color: var(--mc-fg);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
body.mc-collapsed:not(.mc-hover-expanded) .mc-brand-left {
  opacity: 0;
  pointer-events: none;
}
.mc-toggle {
  background: var(--mc-panel);
  border: 1px solid var(--mc-border);
  border-radius: 10px;
  color: var(--mc-muted);
  width: 32px;
  height: 32px;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  padding: 0;
  flex-shrink: 0;
  position: absolute;
  right: 16px;
  top: 14px;
  transition: color 0.15s, background-color 0.15s, border-color 0.15s;
}
.mc-toggle:hover {
  color: var(--mc-fg);
  border-color: var(--mc-accent);
}
.mc-toggle-icon-open,
.mc-toggle-icon-close {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 19px;
  height: 19px;
}
.mc-toggle-icon-open svg,
.mc-toggle-icon-close svg {
  width: 19px !important;
  height: 19px !important;
  display: block;
}
/* When collapsed (not hover-expanded): show OPEN icon (> ≡), hide CLOSE icon */
body.mc-collapsed:not(.mc-hover-expanded) .mc-toggle-icon-open {
  display: flex;
}
body.mc-collapsed:not(.mc-hover-expanded) .mc-toggle-icon-close {
  display: none;
}
/* When expanded (hover-expanded OR pinned): show CLOSE icon (≡ <), hide OPEN icon */
body:not(.mc-collapsed) .mc-toggle-icon-open,
body.mc-hover-expanded .mc-toggle-icon-open {
  display: none;
}
body:not(.mc-collapsed) .mc-toggle-icon-close,
body.mc-hover-expanded .mc-toggle-icon-close {
  display: flex;
}

/* Nav Menu List */
.mc-nav {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 10px 8px;
  flex: 1;
  overflow-y: auto;
  overflow-x: hidden;
  scrollbar-width: thin;
  scrollbar-color: var(--mc-border) transparent;
}
.mc-nav::-webkit-scrollbar {
  width: 4px;
}
.mc-nav::-webkit-scrollbar-thumb {
  background: var(--mc-border);
  border-radius: 4px;
}
/* When collapsed, hide scrollbars completely so icons remain centered without shift */
body.mc-collapsed:not(.mc-hover-expanded) .mc-nav {
  scrollbar-width: none;
  -ms-overflow-style: none;
}
body.mc-collapsed:not(.mc-hover-expanded) .mc-nav::-webkit-scrollbar {
  display: none;
}
.mc-nav-item {
  height: 42px;
  box-sizing: border-box;
  display: flex;
  align-items: center;
  justify-content: flex-start;
  gap: 12px;
  padding: 0 14.5px;
  border-radius: 10px;
  color: var(--mc-muted);
  text-decoration: none;
  font-size: 12px !important;
  font-weight: 500;
  border: 1px solid transparent;
  position: relative;
  transition: color 0.15s ease, background 0.15s ease, border-color 0.15s ease;
  white-space: nowrap;
  overflow: hidden;
}
.mc-nav-item:hover {
  color: var(--mc-fg);
  background: var(--mc-hover);
  border-color: var(--mc-border);
  text-decoration: none;
}
.mc-nav-item.mc-active {
  color: var(--mc-active-fg);
  background: var(--mc-accent-soft);
  border-color: var(--mc-accent-border);
  font-weight: 600;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.08);
}
.mc-nav-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  width: 19px;
  height: 19px;
}
.mc-nav-icon svg {
  width: 19px !important;
  height: 19px !important;
  display: block;
}
.mc-nav-label {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 12px !important;
  line-height: 1.3;
  opacity: 1;
  transition: opacity 0.15s ease;
}
body.mc-collapsed:not(.mc-hover-expanded) .mc-nav-label {
  opacity: 0;
  pointer-events: none;
}

/* Tooltip on Collapsed Mode */
body.mc-collapsed:not(.mc-hover-expanded) .mc-nav-item:hover::after {
  content: attr(data-tooltip);
  position: absolute;
  left: 100%;
  top: 50%;
  transform: translateY(-50%);
  margin-left: 10px;
  background: var(--mc-bg);
  color: var(--mc-active-fg);
  padding: 6px 12px;
  border-radius: 8px;
  font-size: 12px;
  font-weight: 600;
  white-space: nowrap;
  box-shadow: 0 4px 14px rgba(0, 0, 0, 0.35);
  border: 1px solid var(--mc-border);
  z-index: 1000;
  pointer-events: none;
}

/* Sidebar Footer */
.mc-footer {
  border-top: 1px solid var(--mc-border);
  padding: 10px 8px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.mc-footer-status {
  height: 36px;
  box-sizing: border-box;
  display: flex;
  align-items: center;
  justify-content: flex-start;
  gap: 10px;
  padding: 0 20px;
  font-size: 11.5px;
  color: var(--mc-muted);
  position: relative;
  overflow: hidden;
  white-space: nowrap;
}
.mc-dot-status {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex-shrink: 0;
  transition: all 0.25s ease;
}
.mc-dot-connected {
  background: #22c55e;
  box-shadow: 0 0 8px rgba(34, 197, 94, 0.75);
}
.mc-dot-disconnected {
  background: #ef4444;
  box-shadow: 0 0 8px rgba(239, 68, 68, 0.75);
}
.mc-footer-status span {
  opacity: 1;
  transition: opacity 0.15s ease;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
}
body.mc-collapsed:not(.mc-hover-expanded) .mc-footer-status span {
  opacity: 0;
  pointer-events: none;
}
body.mc-collapsed:not(.mc-hover-expanded) .mc-footer-status:hover::after {
  content: attr(data-tooltip);
  position: absolute;
  left: 100%;
  top: 50%;
  transform: translateY(-50%);
  margin-left: 10px;
  background: var(--mc-bg);
  color: var(--mc-active-fg);
  padding: 6px 12px;
  border-radius: 8px;
  font-size: 12px;
  font-weight: 600;
  white-space: nowrap;
  box-shadow: 0 4px 14px rgba(0, 0, 0, 0.35);
  border: 1px solid var(--mc-border);
  z-index: 1000;
  pointer-events: none;
}

/* Main Content Wrapper */
.mc-main {
  flex: 1;
  min-width: 0;
  min-height: 100vh;
  display: flex;
  flex-direction: column;
  overflow-y: auto;
  margin-left: var(--mc-sb-width);
  transition: margin-left 0.2s cubic-bezier(0.4, 0, 0.2, 1);
}
body.mc-collapsed .mc-main {
  margin-left: var(--mc-sb-collapsed);
}
.mc-main > main {
  max-width: 1080px;
  width: 100%;
  margin: 0 auto;
  padding: 24px 20px;
  box-sizing: border-box;
}

/* 3D Office override */
.mc-office-main {
  padding: 0;
  overflow-y: auto;
  overflow-x: hidden;
  height: 100vh;
}
.mc-office-main #hq {
  height: 100vh;
  box-sizing: border-box;
}

/* Mobile top bar & backdrop (hidden on desktop) */
.mc-mobile-bar {
  display: none;
}
.mc-mobile-backdrop {
  display: none;
}

/* Mobile responsive */
@media (max-width: 768px) {
  .mc-shell {
    flex-direction: column;
  }
  .mc-mobile-bar {
    display: flex;
    align-items: center;
    gap: 12px;
    height: 52px;
    padding: 0 14px;
    background: var(--mc-bg);
    border-bottom: 1px solid var(--mc-border);
    position: sticky;
    top: 0;
    z-index: 90;
    flex-shrink: 0;
    font-family: Inter, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  }
  .mc-mobile-btn {
    background: var(--mc-panel);
    border: 1px solid var(--mc-border);
    border-radius: 10px;
    color: var(--mc-fg);
    width: 36px;
    height: 36px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    cursor: pointer;
    padding: 0;
    flex-shrink: 0;
  }
  .mc-mobile-btn:active {
    border-color: var(--mc-accent);
  }
  .mc-mobile-brand {
    display: flex;
    align-items: center;
    gap: 8px;
    color: var(--mc-fg);
    text-decoration: none;
    font-size: 15px;
    font-weight: 700;
    min-width: 0;
  }
  .mc-mobile-backdrop {
    position: fixed;
    inset: 0;
    background: rgba(0, 0, 0, 0.55);
    z-index: 199;
  }
  body.mc-mobile-open .mc-mobile-backdrop {
    display: block;
  }
  .mc-sidebar,
  body.mc-collapsed:not(.mc-hover-expanded) .mc-sidebar {
    position: fixed;
    width: var(--mc-sb-width) !important;
    min-width: var(--mc-sb-width) !important;
    z-index: 200;
    transform: translateX(-100%);
    transition: transform 0.22s cubic-bezier(0.4, 0, 0.2, 1);
    box-shadow: 0 0 30px rgba(0, 0, 0, 0.6);
  }
  body.mc-mobile-open .mc-sidebar,
  body.mc-mobile-open.mc-collapsed:not(.mc-hover-expanded) .mc-sidebar {
    transform: translateX(0);
  }
  body.mc-collapsed:not(.mc-hover-expanded) .mc-brand-left,
  body.mc-collapsed:not(.mc-hover-expanded) .mc-nav-label,
  body.mc-collapsed:not(.mc-hover-expanded) .mc-footer-status span {
    opacity: 1 !important;
    pointer-events: auto !important;
  }
  body.mc-collapsed:not(.mc-hover-expanded) .mc-toggle-icon-open {
    display: none !important;
  }
  body.mc-collapsed:not(.mc-hover-expanded) .mc-toggle-icon-close {
    display: flex !important;
  }
  .mc-main, body.mc-collapsed .mc-main {
    margin-left: 0 !important;
    min-height: calc(100vh - 52px);
  }
  .mc-main > main {
    padding: 16px 14px;
  }
  .mc-office-main {
    height: calc(100vh - 52px);
  }
  .mc-office-main #hq {
    height: auto;
    min-height: 100%;
  }
}
"""

SIDEBAR_JS = r"""
<script>
(function() {
  const STORAGE_KEY = 'mc_sidebar_collapsed';
  // Default to collapsed (icon-only mode with auto-expand on 1s hover), unless user explicitly pinned it ('pinned')
  const savedPref = localStorage.getItem(STORAGE_KEY);
  const isCollapsed = (savedPref !== 'pinned');
  if (isCollapsed) {
    document.body.classList.add('mc-collapsed');
  }

  let hoverTimer = null;
  let leaveTimer = null;

  function initHoverExpand() {
    const sb = document.querySelector('.mc-sidebar');
    if (!sb) return;

    sb.addEventListener('mouseenter', function() {
      // Clear any pending collapse timer if user re-enters
      if (leaveTimer) {
        clearTimeout(leaveTimer);
        leaveTimer = null;
      }
      // Only schedule hover expansion if sidebar is currently collapsed and not yet expanded
      if (document.body.classList.contains('mc-collapsed') && !document.body.classList.contains('mc-hover-expanded')) {
        hoverTimer = setTimeout(function() {
          document.body.classList.add('mc-hover-expanded');
        }, 300); // 300ms hover delay (ideal hover intent threshold)
      }
    });

    sb.addEventListener('mouseleave', function() {
      // Cancel hover expansion if mouse leaves before 1 second
      if (hoverTimer) {
        clearTimeout(hoverTimer);
        hoverTimer = null;
      }
      // If sidebar was auto-expanded by hover, auto-close it when mouse leaves
      if (document.body.classList.contains('mc-hover-expanded')) {
        leaveTimer = setTimeout(function() {
          document.body.classList.remove('mc-hover-expanded');
        }, 180); // Grace buffer to prevent flickering
      }
    });
  }

  function initToggle() {
    const btn = document.getElementById('mc-toggle-btn');
    if (!btn) return;
    btn.addEventListener('click', function(e) {
      e.preventDefault();
      e.stopPropagation();
      if (window.matchMedia('(max-width: 768px)').matches) {
        document.body.classList.remove('mc-mobile-open');
        return;
      }
      if (hoverTimer) { clearTimeout(hoverTimer); hoverTimer = null; }
      if (leaveTimer) { clearTimeout(leaveTimer); leaveTimer = null; }

      const isHovered = document.body.classList.contains('mc-hover-expanded');
      const isCol = document.body.classList.contains('mc-collapsed');

      if (isHovered || isCol) {
        // Pin open permanently
        document.body.classList.remove('mc-hover-expanded');
        document.body.classList.remove('mc-collapsed');
        localStorage.setItem(STORAGE_KEY, 'pinned');
      } else {
        // Unpin and collapse back to icon mode with auto-expand
        document.body.classList.remove('mc-hover-expanded');
        document.body.classList.add('mc-collapsed');
        localStorage.setItem(STORAGE_KEY, 'collapsed');
      }

      setTimeout(function() {
        window.dispatchEvent(new Event('resize'));
      }, 240);
    });
  }

  function initMobileMenu() {
    const mobBtn = document.getElementById('mc-mobile-menu-btn');
    const backdrop = document.getElementById('mc-mobile-backdrop');
    if (mobBtn) {
      mobBtn.addEventListener('click', function(e) {
        e.preventDefault();
        e.stopPropagation();
        document.body.classList.toggle('mc-mobile-open');
      });
    }
    if (backdrop) {
      backdrop.addEventListener('click', function() {
        document.body.classList.remove('mc-mobile-open');
      });
    }
    document.querySelectorAll('.mc-sidebar .mc-nav-item').forEach(function(el) {
      el.addEventListener('click', function() {
        document.body.classList.remove('mc-mobile-open');
      });
    });
    document.addEventListener('keydown', function(e) {
      if (e.key === 'Escape') {
        document.body.classList.remove('mc-mobile-open');
      }
    });
  }

  function checkLLM() {
    fetch('/api/llm-status')
      .then(function(r) { return r.json(); })
      .then(function(d) {
        const dot = document.getElementById('mc-llm-dot');
        const txt = document.getElementById('mc-llm-text');
        const box = document.getElementById('mc-llm-status');
        if (!dot || !txt) return;
        if (d.connected) {
          dot.className = 'mc-dot-status mc-dot-connected';
          txt.textContent = 'Connected';
          if (box) box.setAttribute('data-tooltip', 'LLM Connected' + (d.provider ? ' (' + d.provider + ')' : ''));
        } else {
          dot.className = 'mc-dot-status mc-dot-disconnected';
          txt.textContent = 'Disconnected';
          if (box) box.setAttribute('data-tooltip', 'LLM Disconnected (No API Key)');
        }
      })
      .catch(function() {});
  }

  function initAll() {
    initHoverExpand();
    initToggle();
    initMobileMenu();
    checkLLM();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initAll);
  } else {
    initAll();
  }
  setInterval(checkLLM, 8000);
})();
</script>
"""


def is_llm_connected() -> bool:
    """Cek cepat apakah ada kredensial LLM yang aktif."""
    try:
        from core.config import ROOT
        import sqlite3
        db_p = ROOT / "data" / "karyawan.db"
        if db_p.exists():
            conn = sqlite3.connect(str(db_p))
            cur = conn.cursor()
            cur.execute("SELECT count(*) FROM connections WHERE active = 1 AND api_key != ''")
            cnt = cur.fetchone()[0]
            conn.close()
            if cnt > 0:
                return True
        env_p = ROOT / ".env"
        if env_p.exists():
            for line in env_p.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line.startswith(("GEMINI_API_KEY=", "ANTHROPIC_API_KEY=", "OPENAI_API_KEY=", "NINEROUTER_API_KEY=")):
                    val = line.split("=", 1)[1].strip().strip('"').strip("'")
                    if val and not val.startswith("isi-"):
                        return True
    except Exception:
        pass
    return False


def render_sidebar(current_path: str = "/", mode: str = "owner", token: str = "") -> str:
    """Renders the left Mission Control navigation sidebar."""
    owner = (mode == "owner")
    base_office = "/office" if owner else f"/office/v/{token}"
    base_board = "/office/board" if owner else f"/office/v/{token}/board"

    # Define navigation links
    links = [
        {"id": "office", "label": "Kantor 3D", "href": base_office, "icon": "office", "match": lambda p: p.startswith("/office") and not p.endswith("/board")},
        {"id": "board", "label": "Papan", "href": base_board, "icon": "board", "match": lambda p: p.endswith("/board")},
    ]

    if owner:
        links.extend([
            {"id": "team", "label": "Tim AI", "href": "/", "icon": "team", "match": lambda p: p == "/" or p.startswith("/agent/")},
            {"id": "artifacts", "label": "Artifacts", "href": "/artifacts", "icon": "artifact", "match": lambda p: p.startswith("/artifacts")},
            {"id": "cases", "label": "Case", "href": "/cases", "icon": "cases", "match": lambda p: p.startswith("/cases")},
            {"id": "approvals", "label": "Persetujuan", "href": "/approvals", "icon": "approvals", "match": lambda p: p.startswith("/approvals")},
            {"id": "knowledge", "label": "Memori (RAG)", "href": "/pengetahuan", "icon": "knowledge", "match": lambda p: p.startswith("/pengetahuan") or p.startswith("/memory/")},
            {"id": "crm", "label": "CRM Rekrutmen", "href": "/crm", "icon": "crm", "match": lambda p: p.startswith("/crm")},
            {"id": "whatsapp", "label": "WhatsApp", "href": "/whatsapp", "icon": "whatsapp", "match": lambda p: p.startswith("/whatsapp")},
            {"id": "audit", "label": "Audit Log", "href": "/audit", "icon": "audit", "match": lambda p: p.startswith("/audit")},
            {"id": "settings", "label": "Settings", "href": "/settings", "icon": "settings", "match": lambda p: p.startswith("/settings")},
        ])

    nav_items_html = []
    for link in links:
        is_active = link["match"](current_path)
        active_cls = " mc-active" if is_active else ""
        icon_svg = ICONS.get(link["icon"], "")
        nav_items_html.append(
            f'<a href="{html.escape(link["href"])}" class="mc-nav-item{active_cls}" data-tooltip="{html.escape(link["label"])}">'
            f'<span class="mc-nav-icon">{icon_svg}</span>'
            f'<span class="mc-nav-label">{html.escape(link["label"])}</span>'
            f'</a>'
        )

    # Footer item
    footer_action = ""
    if owner:
        logout_svg = ICONS.get("logout", "")
        footer_action = (
            f'<a href="/logout" class="mc-nav-item" data-tooltip="Keluar">'
            f'<span class="mc-nav-icon">{logout_svg}</span>'
            f'<span class="mc-nav-label">Keluar</span>'
            f'</a>'
        )
    else:
        login_svg = ICONS.get("login", "")
        footer_action = (
            f'<a href="/login" class="mc-nav-item" data-tooltip="Masuk Owner">'
            f'<span class="mc-nav-icon">{login_svg}</span>'
            f'<span class="mc-nav-label">Masuk</span>'
            f'</a>'
        )

    brand_link = base_office if not owner else "/"
    connected = is_llm_connected()
    dot_cls = "mc-dot-connected" if connected else "mc-dot-disconnected"
    status_label = "Connected" if connected else "Disconnected"
    tooltip_lbl = f"LLM {status_label}"

    return (
        '<div class="mc-mobile-bar">'
        f'  <button id="mc-mobile-menu-btn" class="mc-mobile-btn" type="button" aria-label="Buka Menu">{ICONS["menu"]}</button>'
        f'  <a href="{html.escape(brand_link)}" class="mc-mobile-brand">'
        f'    <span class="mc-brand-icon">{ICONS["logo"]}</span>'
        '    <span>AI Office</span>'
        '  </a>'
        '</div>'
        '<div id="mc-mobile-backdrop" class="mc-mobile-backdrop"></div>'
        '<aside class="mc-sidebar">'
        '  <div class="mc-brand">'
        f'   <a href="{html.escape(brand_link)}" class="mc-brand-left">'
        f'     <span class="mc-brand-icon">{ICONS["logo"]}</span>'
        '     <span class="mc-brand-title">AI Office</span>'
        '   </a>'
        f'   <button id="mc-toggle-btn" class="mc-toggle" title="Toggle Sidebar" type="button">'
        f'     <span class="mc-toggle-icon-open">{ICONS["sidebar_open"]}</span>'
        f'     <span class="mc-toggle-icon-close">{ICONS["sidebar_close"]}</span>'
        f'   </button>'
        '  </div>'
        '  <nav class="mc-nav">'
        + "".join(nav_items_html) +
        '  </nav>'
        '  <div class="mc-footer">'
        f'    <div class="mc-footer-status" id="mc-llm-status" data-tooltip="{tooltip_lbl}">'
        f'      <div class="mc-dot-status {dot_cls}" id="mc-llm-dot"></div>'
        f'      <span id="mc-llm-text">{status_label}</span>'
        '    </div>'
        + footer_action +
        '  </div>'
        '</aside>'
    )
