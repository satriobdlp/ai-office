"""Peluncur 1-Klik AI Office Online menggunakan Cloudflare Quick Tunnel.
100% Gratis, Tanpa Kartu Kredit, Dapat Diakses dari Mana Saja via HTTPS.
"""
import os
import re
import subprocess
import sys
import time
from pathlib import Path

# Pastikan output terminal mendukung UTF-8 di Windows
if sys.stdout.encoding != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

from core.config import Settings

CLOUDFLARED = ROOT / "tools" / "cloudflared.exe"
PYTHON = sys.executable

def cleanup_port(port: int):
    """Bebaskan port jika ada proses sebelumnya yang masih tersangkut."""
    try:
        cmd = f'netstat -ano | findstr :{port}'
        out = subprocess.check_output(cmd, shell=True, text=True, stderr=subprocess.DEVNULL)
        for line in out.splitlines():
            parts = line.strip().split()
            if len(parts) >= 5 and "LISTENING" in parts:
                pid = int(parts[-1])
                if pid != os.getpid():
                    subprocess.run(f"taskkill /F /PID {pid}", shell=True, capture_output=True)
    except Exception:
        pass

def main():
    settings = Settings.from_env()
    port = settings.dashboard_port
    host = "127.0.0.1"

    print("=" * 65, flush=True)
    print(">> MEMULAI AI OFFICE & MEMBUAT TAUTAN ONLINE (CLOUDFLARE)...", flush=True)
    print("=" * 65, flush=True)

    if not CLOUDFLARED.exists():
        print(f"[-] Error: cloudflared.exe tidak ditemukan di {CLOUDFLARED}", flush=True)
        sys.exit(1)

    # Bersihkan port jika ada server lama yang menggantung
    cleanup_port(port)
    time.sleep(1)

    env = os.environ.copy()
    env["PYTHONUNBUFFERED"] = "1"

    # 1. Jalankan server AI Office (FastAPI + Telegram + Ming)
    server_proc = subprocess.Popen(
        [PYTHON, "run.py", "serve"],
        cwd=str(ROOT),
        env=env,
    )

    # Tunggu beberapa detik agar uvicorn siap
    time.sleep(3)

    # 2. Jalankan cloudflared tunnel ke port yang sesuai (8899)
    tunnel_proc = subprocess.Popen(
        [str(CLOUDFLARED), "tunnel", "--url", f"http://{host}:{port}"],
        cwd=str(ROOT),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
    )

    public_url = None
    url_pattern = re.compile(r"https://[a-zA-Z0-9\-]+\.trycloudflare\.com")

    # Baca output tunnel untuk mendapatkan URL publik
    for line in tunnel_proc.stdout:
        m = url_pattern.search(line)
        if m:
            public_url = m.group(0)
            break

    if not public_url:
        print("[-] Gagal mendapatkan tautan publik dari Cloudflare.", flush=True)
        server_proc.terminate()
        tunnel_proc.terminate()
        sys.exit(1)

    print("\n" + "=" * 65, flush=True)
    print(">> AI OFFICE TELAH ONLINE & SIAP DIGUNAKAN! <<", flush=True)
    print("=" * 65, flush=True)
    print("Tautan Publik (Buka di Browser HP / Laptop):", flush=True)
    print(f"   👉 {public_url}", flush=True)
    print("", flush=True)
    print("Endpoint Android Chat:", flush=True)
    print(f"   👉 {public_url}/api/chat/ming", flush=True)
    print("=" * 65, flush=True)
    print("Catatan: Biarkan jendela ini terbuka selama Anda ingin mengaksesnya.", flush=True)
    print("Tekan Ctrl + C di terminal ini untuk mematikan kapan saja.\n", flush=True)

    try:
        tunnel_proc.wait()
    except KeyboardInterrupt:
        print("\n>> Mematikan AI Office...", flush=True)
        tunnel_proc.terminate()
        server_proc.terminate()
        print(">> AI Office telah dimatikan.", flush=True)

if __name__ == "__main__":
    main()
