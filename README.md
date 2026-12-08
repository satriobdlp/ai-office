# AI Office — Autonomous Multi-Agent Studio & 3D Virtual HQ

![Version](https://img.shields.io/badge/version-1.0.0-2563eb?style=flat-square)
![Python](https://img.shields.io/badge/Python-3.11+-3776ab?style=flat-square&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)
![Node.js](https://img.shields.io/badge/Node.js-Baileys_WhatsApp-339933?style=flat-square&logo=nodedotjs&logoColor=white)
![Three.js](https://img.shields.io/badge/Three.js-3D_Virtual_HQ-000000?style=flat-square&logo=threedotjs&logoColor=white)

A self-hosted **multi-agent AI operations platform** featuring an interactive **Three.js 3D Virtual Office**, an **Obsidian-compatible Markdown knowledge vault**, **WhatsApp & Telegram channels**, automated **`.docx`/`.xlsx` deliverable generation**, and a **Recruitment CRM**.

---

## Architecture Overview

```text
  Telegram (Polling / Webhook) ──┐
  WhatsApp (Baileys Node Bridge)─┼─► Runtime & EventBus ─► Agent Tool Loop ─► Multi-Provider LLM Router
  Web Dashboard & 3D HQ (SSE)  ──┘          │                     │             (Gemini / Anthropic / OpenAI / 9Router)
  APScheduler (Crons & Meetings) ───────────┘                     ▼
                                                  Vault (FTS5) · Skills/SOP · Workflow Gates
                                                  Office Docs (.docx/.xlsx) · Web Intel · CRM
```

### Key Capabilities

- **Hierarchical Multi-Agent Runtime (`core/runtime.py`, `core/agent.py`, `core/org.py`)**
  - Active 6-agent creative & operations studio (`ming` Orchestrator, `hao` Content Strategy, `kai` Copywriter, `jun` Editorial Planner, `feng` Social Media Analyst, `lin` Client Relations & WhatsApp CRM), plus a 23-agent enterprise division schema (`N.A.T.A.`).
  - Supports scoped delegation (`delegasi_ke`, max depth 2), asynchronous inter-agent `Inbox`, human-in-the-loop tool approvals (`core/approval.py`), and a 0-token background `watchdog()` for stuck/errored agents.
- **Multi-Provider LLM Router (`core/llm.py`, `core/connections.py`)**
  - Native Anthropic Messages API adapter alongside OpenAI-compatible routing for **Google Gemini**, **OpenAI**, and **9Router**, with automatic fallback chains, runtime credential management (`/settings/credentials`), and token usage tracking (`llm_usage`).
- **3D Virtual Office & Responsive Dashboard (`dashboard/`)**
  - Real-time **Three.js** isometric HQ streamed via Server-Sent Events (`/office/stream`), read-only team sharing (`/office/v/<token>`), non-WebGL Kanban board (`/office/board`), Plan/Build command bar with slide-over chat drawer, and responsive mobile drawer navigation.
- **Obsidian Knowledge Vault & SOP Library (`core/vault.py`, `core/memory.py`, `core/skills.py`)**
  - SQLite FTS5 search across `vault/` Markdown notes and agent facts, mandatory pre-task `briefing()` injection, and a lazy-loaded `SkillLibrary` with draft SOP creation and owner approval (`/pengetahuan`).
- **WhatsApp Bridge & Recruitment CRM (`bridge-wa/`, `channels/whatsapp.py`, `dashboard/crm_view.py`)**
  - Express + `@whiskeysockets/baileys` Multi-Device daemon with QR pairing, zero-token smart triage (`classify_message_intent`), Vault Markdown RAG replies, applicant position tracking, and per-contact **AI vs. Manual Human** handover.
- **Automated Deliverables, Web Intel & Google Drive Sync (`core/office_docs.py`, `core/web_intel.py`, `core/gdrive.py`)**
  - Generates formatted Word (`.docx`) and Excel (`.xlsx`) reports into dated `Artifact/YYYY-MM-DD/` folders, mirrors artifacts to Google Drive for Desktop, and equips agents with DuckDuckGo search, YouTube transcript extraction, and social post parsing.
- **Telegram Bot, Scheduled Crons & Workflow Gates (`channels/telegram_bot.py`, `core/scheduler.py`, `core/rapat.py`, `core/workflow.py`)**
  - Multi-user Telegram bot with inline approval buttons, APScheduler per-agent schedules, automated morning/evening meeting summaries (`vault/Rapat/`), and a deterministic `INTAKE → CLOSED` case/artifact/gate state machine.

---

## Security & Guardrails

- **Authentication & Sessions:** HMAC-signed `HttpOnly` (`SameSite=Strict`) cookies, constant-time password comparison, and login rate-limiting.
- **Network & Tool Controls:** `http_get` blocks private/loopback/link-local IPs (anti-SSRF) and disables automatic redirects; shell execution requires explicit human approval (`requires_approval=True`) with sanitized environment variables and timeouts.
- **Memory & Auditability:** Memory writes reject credential-like patterns; every tool execution, delegation, and approval decision is recorded in SQLite `audit`.

---

## Tech Stack

- **Backend:** Python 3.11+, FastAPI, Uvicorn, SQLite (WAL mode + FTS5), APScheduler, `httpx`, `python-docx`, `openpyxl`
- **WhatsApp Gateway:** Node.js, Express, `@whiskeysockets/baileys`, `qrcode`
- **Frontend:** Vanilla JS, Three.js (r159), Server-Sent Events (SSE), responsive CSS
- **Deployment:** Local / Tailscale private HTTPS (`tailscale serve`), Docker (`Dockerfile` / `docker-compose.yml` + Caddy), Render (`render.yaml`)

---

## Quick Start (Local)

```bash
# 1. Python environment
python -m venv .venv
# Windows: .venv\Scripts\activate  |  Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt

# 2. WhatsApp bridge dependencies (optional, for WhatsApp channel)
cd bridge-wa && npm install && cd ..

# 3. Configure environment
cp .env.example .env
# Set DASHBOARD_PASSWORD, DASHBOARD_SECRET, and your LLM API key (e.g. GEMINI_API_KEY)

# 4. Verify setup & run
python run.py check
python run.py serve
```

Open `http://127.0.0.1:8899` (or your configured `DASHBOARD_PORT`).  
Health check endpoint: `GET /healthz` → `{"ok": true, "version": "1.0.0", "agents": 6}`.

---

## Project Structure

```text
├── agents/            # Per-agent SOUL.md, config.yaml, MEMORY.md
├── bridge-wa/         # Node.js Baileys WhatsApp Multi-Device bridge
├── channels/          # Telegram polling/webhook & WhatsApp RAG/triage logic
├── core/              # Agent loop, LLM router, vault, skills, workflow, scheduler, tools
├── dashboard/         # FastAPI app, Three.js 3D HQ, CRM, WhatsApp, Knowledge & Settings UIs
├── deploy/            # VPS setup, Caddyfile, backup cron scripts
├── docs/              # Architecture, model, Obsidian, and deployment guides
├── plugins/           # Extensible tool plugins (e.g., Google Apps Script Sheets)
├── skills_shared/     # Shared SOPs and Obsidian formatting skills
├── tests/             # Offline unit & integration tests
├── tools/             # Agent generator, 3D demo launcher, backup utility
└── vault/             # Obsidian-compatible Markdown knowledge base
```
