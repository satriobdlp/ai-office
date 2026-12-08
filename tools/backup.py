"""Backup konsisten database (SQLite online backup) + memori & konfigurasi agen.

  python tools/backup.py --out /app/backups --keep 14
Aman dijalankan saat aplikasi hidup (memakai API backup SQLite, bukan salin file mentah).
"""
from __future__ import annotations

import argparse
import os
import sqlite3
import sys
import tarfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def backup(db_path: Path, agents_dir: Path, out_dir: Path, keep: int, vault_dir: Path | None = None) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    snap = out_dir / f"karyawan-{stamp}.db"
    if db_path.exists():
        src = sqlite3.connect(str(db_path))
        dst = sqlite3.connect(str(snap))
        with dst:
            src.backup(dst)
        dst.close()
        src.close()
    tar = out_dir / f"karyawan-{stamp}.tar.gz"
    with tarfile.open(tar, "w:gz") as t:
        if snap.exists():
            t.add(snap, arcname="karyawan.db")
        for p in sorted(agents_dir.glob("*")):
            if not p.is_dir():
                continue
            for f in ("config.yaml", "SOUL.md", "MEMORY.md"):
                if (p / f).exists():
                    t.add(p / f, arcname=f"agents/{p.name}/{f}")
            for d in ("skills", "workspace"):
                if (p / d).exists():
                    t.add(p / d, arcname=f"agents/{p.name}/{d}")
        if vault_dir and Path(vault_dir).exists():
            t.add(vault_dir, arcname="vault", filter=lambda ti: None if "/.obsidian/workspace" in ti.name or "/.trash" in ti.name else ti)
    snap.unlink(missing_ok=True)
    olds = sorted(out_dir.glob("karyawan-*.tar.gz"))
    for old in olds[:-keep] if keep > 0 else []:
        old.unlink()
    return tar


def main() -> int:
    from core.config import Settings
    st = Settings.from_env()
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.environ.get("BACKUP_DIR", str(ROOT / "backups")))
    ap.add_argument("--keep", type=int, default=14)
    a = ap.parse_args()
    path = backup(st.db_path, st.agents_dir, Path(a.out), a.keep, st.vault_path())
    print(f"Backup: {path} ({path.stat().st_size // 1024} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
