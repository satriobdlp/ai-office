#!/usr/bin/env python3
"""Peluncur Karyawan AI.

  python run.py check            # cek konfigurasi & koneksi ke 9Router
  python run.py chat nata        # ngobrol dengan agen dari terminal (uji cepat)
  python run.py serve            # jalankan semuanya: Telegram + jadwal + dashboard
  python run.py rapat pagi       # picu rapat (pagi|malam) pada server yang sedang berjalan (untuk cron sistem)
"""
from __future__ import annotations

import argparse
import sys
import threading
import time

from core.config import Settings
from core.runtime import Runtime


def cmd_check(rt: Runtime) -> int:
    print(f"Penyedia: {', '.join(rt.llm.clients) or '(tidak ada)'} · bawaan: {rt.llm.default_provider()}")
    print("Koneksi :", rt.llm.ping())
    print(f"Vault   : {rt.vault.root} · {len(rt.library.items)} skill/SOP terindeks")
    print(f"Agen    : {len(rt.agents)}")
    for n, a in rt.agents.items():
        tg = "telegram ON" if a.cfg.telegram_token else "telegram OFF"
        print(f"  - {n:10} model={a.cfg.model} tools={len(a.tools)} skills={len(a.skills.items)} "
              f"jadwal={len(a.cfg.schedules)} {tg} pemilik={len(a.cfg.allowed_chat_ids)} id")
    print("Dashboard password:", "OK" if rt.settings.dashboard_password else "BELUM DIISI (wajib untuk serve)")
    return 0


def cmd_chat(rt: Runtime, name: str) -> int:
    if name not in rt.agents:
        print(f"Agen '{name}' tidak ada. Pilihan: {', '.join(rt.agents)}")
        return 1
    print(f"Ngobrol dengan {rt.agents[name].cfg.title}. Ketik 'keluar' untuk berhenti.")
    rt.senders["telegram"] = lambda a, c, t: print(f"[notifikasi] {t}")
    rt.announcers.append(lambda a, s, row: print(f"[butuh persetujuan #{row['id']}] {row['summary']}"))
    session = "cli:" + name
    while True:
        try:
            text = input("\nAnda > ").strip()
        except (EOFError, KeyboardInterrupt):
            return 0
        if text.lower() in ("keluar", "exit", "quit"):
            return 0
        if text.startswith("/setuju ") or text.startswith("/tolak "):
            res = rt.decide(int(text.split()[1]), text.startswith("/setuju"), by="cli")
            print(res if isinstance(res, str) else f"\n{name} > {res.text}")
            continue
        print(f"\n{name} > {rt.chat(name, session, text).text}")


def cmd_rapat(rt: Runtime, kind: str) -> int:
    import httpx
    s = rt.settings
    tok = s.internal_token or s.dashboard_secret
    if not tok:
        print("Isi INTERNAL_TOKEN (atau DASHBOARD_SECRET) di .env agar cron bisa memicu rapat.")
        return 1
    host = "127.0.0.1" if s.dashboard_host in ("0.0.0.0", "") else s.dashboard_host
    try:
        r = httpx.post(f"http://{host}:{s.dashboard_port}/internal/rapat/{kind}", headers={"X-Internal-Token": tok}, timeout=15)
        print(r.status_code, r.text)
        return 0 if r.status_code == 200 else 1
    except httpx.HTTPError as e:
        print("Server tidak terjangkau:", e)
        return 1


def cmd_serve(rt: Runtime, no_telegram: bool, no_dashboard: bool) -> int:
    from core.scheduler import build_scheduler
    if not no_telegram:
        from channels.telegram_bot import start_telegram
        bots = start_telegram(rt)
        print(f"Telegram: {len(bots)} bot aktif")
    sched = build_scheduler(rt)
    sched.start()
    print(f"Jadwal  : {len(sched.get_jobs())} tugas terdaftar")
    if no_dashboard:
        print("Berjalan tanpa dashboard. Ctrl+C untuk berhenti.")
        try:
            while True:
                time.sleep(3600)
        except KeyboardInterrupt:
            return 0
    import uvicorn
    from dashboard.app import create_app
    s = rt.settings
    print(f"Dashboard: http://{s.dashboard_host}:{s.dashboard_port}")
    uvicorn.run(create_app(rt), host=s.dashboard_host, port=s.dashboard_port, log_level="warning")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", nargs="?", default="serve", choices=["serve", "chat", "check", "rapat"])
    ap.add_argument("agent", nargs="?")
    ap.add_argument("--no-telegram", action="store_true")
    ap.add_argument("--no-dashboard", action="store_true")
    args = ap.parse_args()
    rt = Runtime(Settings.from_env())
    if args.command == "check":
        return cmd_check(rt)
    if args.command == "rapat":
        if args.agent not in ("pagi", "malam"):
            print("Pakai: python run.py rapat pagi|malam")
            return 1
        return cmd_rapat(rt, args.agent)
    if args.command == "chat":
        return cmd_chat(rt, args.agent or next(iter(rt.agents), ""))
    if not args.no_dashboard and not rt.settings.dashboard_password:
        print("DASHBOARD_PASSWORD belum diisi di .env (atau jalankan dengan --no-dashboard).")
        return 1
    return cmd_serve(rt, args.no_telegram, args.no_dashboard)


if __name__ == "__main__":
    sys.exit(main())
