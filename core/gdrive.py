"""Google Drive integration module for AI Office.
Supports real-time mirroring to Google Drive for Desktop (e.g. I:/My Drive/AI Office/Artifact)
and automatic web URL generation (direct file view link or folder link).
"""
from __future__ import annotations

import glob
import os
import shutil
import sqlite3
import time
from pathlib import Path


DEFAULT_GDRIVE_PATH = "I:/My Drive/AI Office/Artifact"
DEFAULT_FOLDER_ID = "1PHTy02Wc6cJnwbpLLN0wB6F7dH1xF52J"  # ID for 'Artifact' in Google Drive


def get_gdrive_dir(settings=None) -> Path | None:
    """Return the configured or auto-detected Google Drive Artifact directory."""
    if settings and getattr(settings, "gdrive_artifact_dir", None):
        p = Path(settings.gdrive_artifact_dir)
        if p.exists():
            return p

    env_path = os.environ.get("GDRIVE_ARTIFACT_PATH") or DEFAULT_GDRIVE_PATH
    if env_path:
        p = Path(env_path)
        if p.exists():
            return p

    # Check drive I: then G: then H:
    for drive in ["I:", "G:", "H:"]:
        candidate = Path(f"{drive}/My Drive/AI Office/Artifact")
        if candidate.exists():
            return candidate

    return None


def get_gdrive_folder_id() -> str:
    """Return the Google Drive folder ID from environment or default."""
    return os.environ.get("GDRIVE_FOLDER_ID") or DEFAULT_FOLDER_ID


def resolve_gdrive_file_id(file_name: str, max_retries: int = 3, delay: float = 0.8) -> str | None:
    """Query Google DriveFS local SQLite metadata to find the cloud file ID."""
    local_app_data = os.environ.get("LOCALAPPDATA")
    if not local_app_data:
        return None

    db_pattern = os.path.join(local_app_data, "Google", "DriveFS", "*", "metadata_sqlite_db")
    dbs = glob.glob(db_pattern)
    if not dbs:
        return None

    for attempt in range(max_retries):
        for db_path in dbs:
            try:
                conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
                cursor = conn.cursor()
                cursor.execute(
                    "SELECT id FROM items WHERE local_title = ? AND trashed = 0 LIMIT 1;",
                    (file_name,),
                )
                row = cursor.fetchone()
                conn.close()
                if row and row[0]:
                    val = str(row[0]).strip()
                    # Only accept real cloud IDs (skip transient local-XXX markers)
                    if not val.startswith("local-") and len(val) >= 20:
                        return val
            except Exception:
                continue

        if attempt < max_retries - 1:
            time.sleep(delay)

    return None


def sync_to_gdrive(local_path: Path, settings=None, wait_for_id: bool = False) -> dict:
    """Mirror a local artifact file to Google Drive and resolve its web URL.

    Returns dict with keys:
      ok (bool), local_path (str), gdrive_path (str|None), gdrive_url (str), file_id (str|None)
    """
    gdrive_base = get_gdrive_dir(settings)
    folder_id = get_gdrive_folder_id()
    folder_url = f"https://drive.google.com/drive/folders/{folder_id}"

    if not gdrive_base or not local_path.exists():
        return {
            "ok": False,
            "local_path": str(local_path),
            "gdrive_path": None,
            "gdrive_url": folder_url,
            "file_id": None,
            "message": "Google Drive directory tidak ditemukan atau file tidak ada.",
        }

    try:
        from .config import ROOT
        artifact_root = (ROOT / "Artifact").resolve()

        if local_path.resolve().is_relative_to(artifact_root):
            rel_parts = local_path.resolve().relative_to(artifact_root).parts
        else:
            from datetime import datetime
            date_str = datetime.now().strftime("%Y-%m-%d")
            rel_parts = (date_str, local_path.name)

        dest = gdrive_base.joinpath(*rel_parts)
        dest.parent.mkdir(parents=True, exist_ok=True)

        shutil.copy2(local_path, dest)

        # Attempt to resolve cloud file ID (if already synced by DriveFS)
        file_id = resolve_gdrive_file_id(local_path.name, max_retries=2 if wait_for_id else 1)
        if file_id:
            gdrive_url = f"https://drive.google.com/file/d/{file_id}/view?usp=sharing"
        else:
            gdrive_url = folder_url

        return {
            "ok": True,
            "local_path": str(local_path),
            "gdrive_path": str(dest).replace("\\", "/"),
            "gdrive_url": gdrive_url,
            "file_id": file_id,
        }
    except Exception as e:
        return {
            "ok": False,
            "local_path": str(local_path),
            "gdrive_path": None,
            "gdrive_url": folder_url,
            "file_id": None,
            "message": str(e),
        }
