"""Manajer koneksi provider LLM (API Keys) untuk AI Office.
Menyimpan dan mengelola koneksi LLM di database SQLite dan sinkronisasi ke .env serta runtime LLM.
"""
from __future__ import annotations

import os
import re
import time
from pathlib import Path
from typing import TYPE_CHECKING

import httpx

from .config import ROOT

if TYPE_CHECKING:
    from .db import DB
    from .runtime import Runtime


DEFAULT_URLS = {
    "gemini": "https://generativelanguage.googleapis.com/v1beta/openai",
    "anthropic": "https://api.anthropic.com",
    "openai": "https://api.openai.com/v1",
    "9router": "http://localhost:20128/v1",
}


def init_db(db: DB) -> None:
    """Inisialisasi tabel connections di SQLite bila belum ada."""
    db.x("""
    CREATE TABLE IF NOT EXISTS connections (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        provider TEXT NOT NULL,
        api_key TEXT NOT NULL,
        base_url TEXT DEFAULT '',
        active INTEGER DEFAULT 1,
        created REAL,
        updated REAL
    )
    """)
    seed_from_env(db)


def seed_from_env(db: DB) -> None:
    """Migrasikan kunci API yang ada di environment/.env bila tabel connections masih kosong."""
    existing = db.q("SELECT count(*) AS cnt FROM connections")
    if existing and existing[0]["cnt"] > 0:
        return

    now = time.time()
    seeds = [
        ("gemini", os.environ.get("GEMINI_API_KEY", ""), os.environ.get("GEMINI_BASE_URL", DEFAULT_URLS["gemini"]), "Google AI Studio"),
        ("anthropic", os.environ.get("ANTHROPIC_API_KEY", ""), os.environ.get("ANTHROPIC_BASE_URL", DEFAULT_URLS["anthropic"]), "Anthropic Claude"),
        ("openai", os.environ.get("OPENAI_API_KEY", ""), os.environ.get("OPENAI_BASE_URL", DEFAULT_URLS["openai"]), "OpenAI"),
        ("9router", os.environ.get("NINEROUTER_API_KEY", ""), os.environ.get("NINEROUTER_BASE_URL", DEFAULT_URLS["9router"]), "9Router"),
    ]
    for prov, key, url, default_name in seeds:
        if key and key.strip() and not key.startswith("isi-"):
            db.x(
                "INSERT INTO connections(name, provider, api_key, base_url, active, created, updated) VALUES (?,?,?,?,?,?,?)",
                (default_name, prov, key.strip(), url.strip(), 1, now, now)
            )


def list_connections(db: DB) -> list[dict]:
    """Ambil daftar semua koneksi."""
    init_db(db)
    return db.q("SELECT * FROM connections ORDER BY id ASC")


def get_connection(db: DB, conn_id: int) -> dict | None:
    """Ambil satu koneksi berdasarkan ID."""
    init_db(db)
    rows = db.q("SELECT * FROM connections WHERE id = ?", (conn_id,))
    return rows[0] if rows else None


def mask_key(key: str) -> str:
    """Mask key untuk keamanan UI: AIzaSy...98a."""
    if not key:
        return ""
    if len(key) <= 8:
        return "*" * len(key)
    return key[:6] + "..." + key[-4:]


def create_connection(db: DB, name: str, provider: str, api_key: str, base_url: str = "", active: bool = True) -> dict:
    """Buat koneksi baru."""
    init_db(db)
    now = time.time()
    url = (base_url or "").strip() or DEFAULT_URLS.get(provider.lower(), "")
    cur = db.x(
        "INSERT INTO connections(name, provider, api_key, base_url, active, created, updated) VALUES (?,?,?,?,?,?,?)",
        (name.strip(), provider.lower().strip(), api_key.strip(), url, 1 if active else 0, now, now)
    )
    return get_connection(db, cur.lastrowid) or {}


def update_connection(db: DB, conn_id: int, name: str, provider: str, api_key: str | None = None,
                      base_url: str = "", active: bool | None = None) -> dict | None:
    """Perbarui koneksi yang ada."""
    init_db(db)
    conn = get_connection(db, conn_id)
    if not conn:
        return None
    now = time.time()
    new_name = name.strip() if name else conn["name"]
    new_provider = provider.lower().strip() if provider else conn["provider"]
    new_key = api_key.strip() if (api_key is not None and api_key != "") else conn["api_key"]
    new_url = base_url.strip() if base_url != "" else conn["base_url"]
    new_active = (1 if active else 0) if active is not None else conn["active"]

    db.x(
        "UPDATE connections SET name=?, provider=?, api_key=?, base_url=?, active=?, updated=? WHERE id=?",
        (new_name, new_provider, new_key, new_url, new_active, now, conn_id)
    )
    return get_connection(db, conn_id)


def toggle_connection(db: DB, conn_id: int) -> dict | None:
    """Toggle status aktif/inaktif koneksi."""
    init_db(db)
    conn = get_connection(db, conn_id)
    if not conn:
        return None
    new_active = 0 if conn["active"] else 1
    db.x("UPDATE connections SET active = ?, updated = ? WHERE id = ?", (new_active, time.time(), conn_id))
    return get_connection(db, conn_id)


def delete_connection(db: DB, conn_id: int) -> bool:
    """Hapus koneksi dari database."""
    init_db(db)
    cur = db.x("DELETE FROM connections WHERE id = ?", (conn_id,))
    return cur.rowcount > 0


def sync_to_env(db: DB, env_path: Path | None = None) -> None:
    """Sinkronkan koneksi aktif ke file .env."""
    p = env_path or (ROOT / ".env")
    conns = list_connections(db)

    # Petakan provider -> koneksi aktif pertama
    active_by_prov: dict[str, dict] = {}
    for c in conns:
        if c["active"] and c["provider"] not in active_by_prov:
            active_by_prov[c["provider"]] = c

    mapping = {
        "gemini": ("GEMINI_API_KEY", "GEMINI_BASE_URL"),
        "anthropic": ("ANTHROPIC_API_KEY", "ANTHROPIC_BASE_URL"),
        "openai": ("OPENAI_API_KEY", "OPENAI_BASE_URL"),
        "9router": ("NINEROUTER_API_KEY", "NINEROUTER_BASE_URL"),
    }

    updates: dict[str, str] = {}
    for prov, (key_var, url_var) in mapping.items():
        if prov in active_by_prov:
            updates[key_var] = active_by_prov[prov]["api_key"]
            updates[url_var] = active_by_prov[prov]["base_url"]
        else:
            updates[key_var] = ""

    if active_by_prov:
        primary_prov = next(iter(active_by_prov))
        updates["LLM_DEFAULT_PROVIDER"] = primary_prov
        if "9router" not in active_by_prov:
            updates["NINEROUTER_BASE_URL"] = "off"
            prov_model = "gemini-3.5-flash-lite" if primary_prov == "gemini" else ("gpt-4o-mini" if primary_prov == "openai" else "claude-3-5-sonnet-latest")
            updates["DEFAULT_MODEL"] = f"{primary_prov}:{prov_model}"
            updates["MODEL_ORCH"] = f"{primary_prov}:{prov_model}"
            updates["MODEL_HEAD"] = f"{primary_prov}:{prov_model}"
            updates["MODEL_SUB"] = f"{primary_prov}:{prov_model}"

    # Baca file .env bila ada, atau gunakan template dari .env.example
    content = ""
    if p.exists():
        content = p.read_text(encoding="utf-8")
    elif (ROOT / ".env.example").exists():
        content = (ROOT / ".env.example").read_text(encoding="utf-8")

    lines = content.splitlines() if content else []
    found_keys = set()
    new_lines = []

    for line in lines:
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and "=" in stripped:
            k, _ = stripped.split("=", 1)
            k = k.strip()
            if k in updates:
                found_keys.add(k)
                new_lines.append(f"{k}={updates[k]}")
                continue
        new_lines.append(line)

    for k, v in updates.items():
        if k not in found_keys and v:
            new_lines.append(f"{k}={v}")

    p.write_text("\n".join(new_lines) + "\n", encoding="utf-8")

    # Update os.environ di proses saat ini
    for k, v in updates.items():
        if v:
            os.environ[k] = v
        elif k in os.environ:
            os.environ.pop(k, None)


def sync_to_runtime(rt: Runtime) -> None:
    """Sinkronkan koneksi aktif langsung ke rt.llm tanpa restart server."""
    if not hasattr(rt.llm, "clients") or not hasattr(rt.llm, "pc"):
        sync_to_env(rt.db)
        return
    from .llm import Anthropic, OpenAICompat
    conns = list_connections(rt.db)
    active_by_prov: dict[str, dict] = {}
    for c in conns:
        if c["active"] and c["provider"] not in active_by_prov:
            active_by_prov[c["provider"]] = c

    # Gemini
    if "gemini" in active_by_prov:
        c = active_by_prov["gemini"]
        url = c["base_url"] or DEFAULT_URLS["gemini"]
        rt.llm.clients["gemini"] = OpenAICompat("Gemini", url, c["api_key"])
        rt.llm.pc.gemini_key = c["api_key"]
        rt.llm.pc.gemini_url = url
    else:
        rt.llm.clients.pop("gemini", None)
        rt.llm.pc.gemini_key = ""

    # Anthropic
    if "anthropic" in active_by_prov:
        c = active_by_prov["anthropic"]
        url = c["base_url"] or DEFAULT_URLS["anthropic"]
        rt.llm.clients["anthropic"] = Anthropic(c["api_key"], url)
        rt.llm.pc.anthropic_key = c["api_key"]
        rt.llm.pc.anthropic_url = url
    else:
        rt.llm.clients.pop("anthropic", None)
        rt.llm.pc.anthropic_key = ""

    # OpenAI
    if "openai" in active_by_prov:
        c = active_by_prov["openai"]
        url = c["base_url"] or DEFAULT_URLS["openai"]
        rt.llm.clients["openai"] = OpenAICompat("OpenAI", url, c["api_key"])
        rt.llm.pc.openai_key = c["api_key"]
        rt.llm.pc.openai_url = url
    else:
        rt.llm.clients.pop("openai", None)
        rt.llm.pc.openai_key = ""

    # 9Router
    if "9router" in active_by_prov:
        c = active_by_prov["9router"]
        url = c["base_url"] or DEFAULT_URLS["9router"]
        rt.llm.clients["9router"] = OpenAICompat("9Router", url, c["api_key"])
        rt.llm.pc.ninerouter_url = url
        rt.llm.pc.ninerouter_key = c["api_key"]
    else:
        rt.llm.clients.pop("9router", None)
        rt.llm.pc.ninerouter_url = ""
        rt.llm.pc.ninerouter_key = ""

    if active_by_prov:
        primary = next(iter(active_by_prov))
        rt.llm.pc.default = primary
        model_name = "gemini-3.5-flash-lite" if primary == "gemini" else ("gpt-4o-mini" if primary == "openai" else "claude-3-5-sonnet-latest")
        target_model = f"{primary}:{model_name}"
        rt.settings.default_model = target_model
        for ag in getattr(rt, "agents", {}).values():
            if not ag.cfg.model or ag.cfg.model == "karyawan-ai":
                ag.cfg.model = target_model

    # Sinkronkan ke .env juga
    sync_to_env(rt.db)


def test_connection(provider: str, api_key: str, base_url: str = "") -> tuple[bool, str]:
    """Tes koneksi langsung ke provider API menggunakan HTTP ping."""
    prov = provider.lower().strip()
    key = api_key.strip()
    url = (base_url or "").strip() or DEFAULT_URLS.get(prov, "")

    if not key:
        return False, "API Key tidak boleh kosong."

    try:
        if prov == "gemini":
            # Endpoint native Gemini models untuk validasi kunci API
            r = httpx.get("https://generativelanguage.googleapis.com/v1beta/models", params={"key": key}, timeout=10.0)
            if r.status_code == 200:
                data = r.json()
                models = [m.get("name", "").replace("models/", "") for m in data.get("models", [])]
                flash_or_pro = [m for m in models if "flash" in m or "pro" in m]
                sample = ", ".join(flash_or_pro[:3]) if flash_or_pro else ", ".join(models[:3])
                return True, f"Koneksi sukses! {len(models)} model aktif terdeteksi ({sample})."
            elif r.status_code in (400, 403):
                err = r.json().get("error", {}).get("message", "API Key tidak valid.")
                return False, f"Google AI Studio menolak: {err}"
            else:
                return False, f"HTTP {r.status_code}: {r.text[:200]}"

        elif prov == "anthropic":
            headers = {"x-api-key": key, "anthropic-version": "2023-06-01"}
            r = httpx.get(f"{url.rstrip('/')}/v1/models", headers=headers, timeout=10.0)
            if r.status_code == 200:
                models = [m.get("id", "") for m in r.json().get("data", [])]
                return True, f"Koneksi sukses ke Anthropic! {len(models)} model terdaftar."
            elif r.status_code == 401:
                return False, "API Key Anthropic tidak valid (401 Unauthorized)."
            else:
                return False, f"Anthropic HTTP {r.status_code}: {r.text[:200]}"

        elif prov in ("openai", "9router"):
            headers = {"Authorization": f"Bearer {key}"}
            r = httpx.get(f"{url.rstrip('/')}/models", headers=headers, timeout=10.0)
            if r.status_code == 200:
                data = r.json()
                models = [m.get("id", "") for m in data.get("data", [])]
                return True, f"Koneksi sukses ke {prov}! {len(models)} model terdaftar."
            elif r.status_code in (401, 403):
                return False, f"Autentikasi gagal ke {prov} ({r.status_code}). Periksa API Key."
            else:
                return False, f"HTTP {r.status_code} dari {prov}: {r.text[:200]}"

        else:
            return False, f"Provider '{provider}' tidak didukung untuk tes otomatis."

    except httpx.TimeoutException:
        return False, f"Timeout menghubungi {provider} ({url}). Periksa koneksi internet."
    except Exception as e:
        return False, f"Gagal menghubungi {provider}: {type(e).__name__}: {str(e)}"
