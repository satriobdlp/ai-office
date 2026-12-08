import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.config import Settings
from core.runtime import Runtime
from core.tools import all_tools

def test_ming_tools():
    st = Settings.from_env()
    rt = Runtime(settings=st)
    tools = all_tools(ROOT / "plugins")

    assert "buat_docx" in tools
    assert "buat_xlsx" in tools
    assert "sinkron_gdrive" in tools

    ming_agent = rt.agents.get("ming")
    assert ming_agent is not None, "Ming agent must be loaded"
    assert "sinkron_gdrive" in ming_agent.tools, "sinkron_gdrive must be registered in Ming's tools"

    ctx = ming_agent.ctx

    # Test creating docx
    res_docx = tools["buat_docx"].fn(ctx, {
        "path": "Brief_Konten_Test.docx",
        "konten_markdown": "# Brief Konten Ming\n\nIni adalah pengujian integrasi Google Drive.",
        "judul": "Brief Konten Ming"
    })
    print("Res buat_docx:\n", res_docx)
    assert "Dokumen Word (.docx) berhasil dibuat" in res_docx
    assert "Google Drive:" in res_docx

    # Test sinkron_gdrive explicitly
    res_sync = tools["sinkron_gdrive"].fn(ctx, {
        "path": "Brief_Konten_Test.docx"
    })
    print("Res sinkron_gdrive:\n", res_sync)
    assert "Berhasil disinkronkan ke Google Drive" in res_sync
    assert "Lokasi Fisik (Lokal):" in res_sync
    assert "Tautan Google Drive:" in res_sync

    # Verify file physically exists in Google Drive
    from datetime import datetime
    date_str = datetime.now().strftime("%Y-%m-%d")
    gdrive_file = Path(f"I:/My Drive/AI Office/Artifact/{date_str}/Brief_Konten_Test.docx")
    assert gdrive_file.exists(), f"File should physically exist in {gdrive_file}"

    # Clean up test artifacts
    local_file = ROOT / "Artifact" / date_str / "Brief_Konten_Test.docx"
    if local_file.exists():
        local_file.unlink()
    if gdrive_file.exists():
        gdrive_file.unlink()

    print("ALL MING GDRIVE E2E TESTS PASSED SUCCESSFULLY!")

if __name__ == "__main__":
    test_ming_tools()
