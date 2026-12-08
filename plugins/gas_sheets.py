"""Plugin integrasi Google Sheets lewat Google Apps Script Web App (lihat docs/gas_endpoint.gs).

Aman karena: kunci rahasia dipakai di server GAS Anda, hanya sheet yang ada di whitelist GAS
yang bisa diakses, dan penulisan data selalu butuh persetujuan manusia.
"""
from __future__ import annotations

import os

import httpx

from core.tools import Tool, ToolContext, ToolError, clip, obj, S


def _call(payload: dict) -> dict:
    url, secret = os.environ.get("GAS_WEBAPP_URL"), os.environ.get("GAS_SHARED_SECRET")
    if not url or not secret:
        raise ToolError("GAS_WEBAPP_URL / GAS_SHARED_SECRET belum diatur di .env")
    try:
        r = httpx.post(url, json={**payload, "secret": secret}, timeout=40, follow_redirects=True)
        data = r.json()
    except (httpx.HTTPError, ValueError) as e:
        raise ToolError(f"Gagal memanggil Apps Script: {type(e).__name__}")
    if not data.get("ok"):
        raise ToolError(f"Apps Script menolak: {data.get('error', 'tidak diketahui')}")
    return data


def sheets_baca(ctx: ToolContext, a: dict) -> str:
    d = _call({"action": "read", "sheet": a.get("sheet", ""), "range": a.get("range", "")})
    rows = d.get("values", [])
    return clip("\n".join(" | ".join(str(c) for c in r) for r in rows) or "(kosong)")


def sheets_tambah_baris(ctx: ToolContext, a: dict) -> str:
    row = a.get("nilai")
    if not isinstance(row, list) or not row:
        raise ToolError("nilai harus berupa daftar kolom, mis. ['2026-10-01','Budi',150000]")
    d = _call({"action": "append", "sheet": a.get("sheet", ""), "row": row})
    return f"Baris ditambahkan di '{a.get('sheet')}' (baris ke-{d.get('row', '?')})."


def register() -> list[Tool]:
    return [
        Tool("sheets_baca", "Baca data dari Google Sheets (sheet harus ada di whitelist Apps Script).",
             obj({"sheet": S("Nama sheet"), "range": S("Contoh A1:F50; kosong = seluruh data (maks 500 baris)")}, ["sheet"]),
             sheets_baca),
        Tool("sheets_tambah_baris", "Tambah satu baris ke Google Sheets. Selalu butuh persetujuan manusia.",
             obj({"sheet": S("Nama sheet"),
                  "nilai": {"type": "array", "items": {}, "description": "Nilai per kolom"}}, ["sheet", "nilai"]),
             sheets_tambah_baris, requires_approval=True),
    ]
