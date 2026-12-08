import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.gdrive import sync_to_gdrive, get_gdrive_dir

def test_sync():
    gdrive_dir = get_gdrive_dir()
    print("Detected Google Drive directory:", gdrive_dir)
    assert gdrive_dir is not None, "Google Drive directory should be detected"
    assert gdrive_dir.exists(), "Google Drive directory should exist"

    test_file = ROOT / "Artifact" / "test_gdrive_sync.txt"
    test_file.parent.mkdir(parents=True, exist_ok=True)
    test_file.write_text("Hello from GDrive Test!", encoding="utf-8")

    res = sync_to_gdrive(test_file)
    print("Sync result:", res)
    assert res["ok"] is True
    assert "https://drive.google.com" in res["gdrive_url"]
    assert res["gdrive_path"] is not None

    gdrive_dest = Path(res["gdrive_path"])
    assert gdrive_dest.exists(), "File should exist in Google Drive folder"

    # Clean up test files
    if test_file.exists():
        test_file.unlink()
    if gdrive_dest.exists():
        gdrive_dest.unlink()

    print("ALL GDRIVE UNIT TESTS PASSED!")

if __name__ == "__main__":
    test_sync()
