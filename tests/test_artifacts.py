"""Unit tests for Artifact/<YYYY-MM-DD> daily storage and dashboard endpoints."""
import os
import sys
import shutil
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from starlette.testclient import TestClient

from core.config import ROOT, Settings, get_daily_artifact_dir
from core.runtime import Runtime
from dashboard.app import create_app


def test_get_daily_artifact_dir():
    today = datetime.now(ZoneInfo("Asia/Jakarta")).strftime("%Y-%m-%d")
    daily_dir = get_daily_artifact_dir(ROOT, "Asia/Jakarta")
    assert daily_dir.exists()
    assert daily_dir.is_dir()
    assert daily_dir.name == today
    assert (daily_dir / ".marking").exists()
    assert (daily_dir / "README.md").exists()
    assert "Artifact Date: " + today in (daily_dir / ".marking").read_text(encoding="utf-8")
    print("test_get_daily_artifact_dir passed")


def test_tools_artifact_storage():
    st = Settings.from_env()
    rt = Runtime(st)
    today = datetime.now(ZoneInfo(st.timezone)).strftime("%Y-%m-%d")

    # Pick an agent with tulis_file
    agent_name = "kai" if "kai" in rt.agents else next(iter(rt.agents))
    ag = rt.agents[agent_name]

    # 1. Direct path to Artifact/<today>/direct.md
    res1 = ag.execute_tool("tulis_file", {"path": f"Artifact/{today}/direct_test.md", "content": "Direct write test"})
    assert "Tersimpan" in res1
    direct_file = ROOT / "Artifact" / today / "direct_test.md"
    assert direct_file.exists()
    assert direct_file.read_text(encoding="utf-8") == "Direct write test"

    # 2. Artifact without date prefix: Artifact/nodate.md -> auto-routes to Artifact/<today>/nodate.md
    res2 = ag.execute_tool("tulis_file", {"path": "Artifact/nodate_test.md", "content": "No date prefix"})
    assert "Tersimpan" in res2
    nodate_file = ROOT / "Artifact" / today / "nodate_test.md"
    assert nodate_file.exists()
    assert nodate_file.read_text(encoding="utf-8") == "No date prefix"

    # 3. Relative workspace path: local.md -> saved in workspace AND copied to Artifact/<today>/local.md
    res3 = ag.execute_tool("tulis_file", {"path": "local_test.md", "content": "Local workspace file"})
    assert "Tersimpan" in res3
    assert (ag.workspace / "local_test.md").exists()
    assert (ROOT / "Artifact" / today / "local_test.md").exists()
    assert (ROOT / "Artifact" / today / "local_test.md").read_text(encoding="utf-8") == "Local workspace file"

    # 4. Read back with baca_file
    read_res = ag.execute_tool("baca_file", {"path": f"Artifact/{today}/direct_test.md"})
    assert "Direct write test" in read_res

    # 5. List with daftar_file
    list_res = ag.execute_tool("daftar_file", {"path": f"Artifact/{today}"})
    assert "direct_test.md" in list_res
    print("test_tools_artifact_storage passed")


def test_workflow_artifact_physical_file():
    st = Settings.from_env()
    rt = Runtime(st)
    today = datetime.now(ZoneInfo(st.timezone)).strftime("%Y-%m-%d")

    # Open case
    c = rt.wf.create_case("ming", "Test Case", "Test Objective", 5000000, "owner")
    cid = c["id"]

    # Transition to DISCOVERY
    rt.wf.transition("ming", cid, "DISCOVERY", "Mulai riset")

    # Submit artifact
    art, msg = rt.wf.submit_artifact(
        "ming", cid, "creative_brief",
        "Ringkasan brief kampanye",
        "Ini adalah isi lengkap dokumen creative brief untuk Brandstoria...",
        evidence=["https://data.com/report | 2026-10-15 | pasar"],
        confidence=0.95
    )

    expected_file = ROOT / "Artifact" / today / f"{cid}_creative_brief_v1.0.0.md"
    assert expected_file.exists(), f"File {expected_file} should exist on disk!"
    content = expected_file.read_text(encoding="utf-8")
    assert "Creative Brief" in content
    assert cid in content
    assert "Ini adalah isi lengkap dokumen creative brief" in content
    print("test_workflow_artifact_physical_file passed")


def test_dashboard_artifacts_endpoints():
    st = Settings.from_env()
    rt = Runtime(st)
    app = create_app(rt)
    client = TestClient(app)

    # Login cookie
    res = client.post("/login", data={"password": st.dashboard_password}, follow_redirects=False)
    assert res.status_code == 303
    cookie = res.cookies["sess"]

    # 1. Browse /artifacts
    r_art = client.get("/artifacts", cookies={"sess": cookie})
    assert r_art.status_code == 200
    assert "Repository Artifact AI Office" in r_art.text

    # 2. View file
    today = datetime.now(ZoneInfo(st.timezone)).strftime("%Y-%m-%d")
    r_view = client.get(f"/artifacts/view/{today}/direct_test.md", cookies={"sess": cookie})
    assert r_view.status_code == 200
    assert "Direct write test" in r_view.text

    # 3. Download file
    r_dl = client.get(f"/artifacts/download/{today}/direct_test.md", cookies={"sess": cookie})
    assert r_dl.status_code == 200
    assert r_dl.text == "Direct write test"

    print("test_dashboard_artifacts_endpoints passed")


def test_orchestrator_file_permissions():
    from core.tools import ToolError
    st = Settings.from_env()
    rt = Runtime(st)
    ming = rt.agents["ming"]

    # 1. Verify Ming has file tools
    assert "baca_file" in ming.tools
    assert "daftar_file" in ming.tools
    assert "tulis_file" in ming.tools

    # 2. Test reading and listing C:\AI Office
    ai_office_dir = ROOT.parent
    test_note = ai_office_dir / "user_brief_test.txt"
    test_note.write_text("Brief from Owner: Launch Campaign Q4", encoding="utf-8")
    try:
        # Read with full Windows path
        content = ming.execute_tool("baca_file", {"path": str(test_note)})
        assert "Brief from Owner: Launch Campaign Q4" in content

        # Read with relative name from AI Office parent folder
        content_rel = ming.execute_tool("baca_file", {"path": "user_brief_test.txt"})
        assert "Brief from Owner: Launch Campaign Q4" in content_rel

        # List C:\AI Office
        list_office = ming.execute_tool("daftar_file", {"path": str(ai_office_dir)})
        assert "user_brief_test.txt" in list_office
        assert "karyawan-ai" in list_office

        # List C:\ or C:
        list_c = ming.execute_tool("daftar_file", {"path": "C:"})
        assert "AI Office" in list_c

        # 3. Test writing security: cannot write to arbitrary system locations outside AI Office
        res_err = ming.execute_tool("tulis_file", {"path": "C:/Windows/System32/hacked.txt", "content": "bad"})
        assert "ERROR" in res_err and "tidak diizinkan" in res_err
    finally:
        if test_note.exists():
            test_note.unlink()

    print("test_orchestrator_file_permissions passed")


def test_office_docx_and_xlsx():
    st = Settings.from_env()
    rt = Runtime(st)
    today = datetime.now(ZoneInfo(st.timezone)).strftime("%Y-%m-%d")
    ming = rt.agents["ming"]

    # 1. Test buat_docx tool
    md_content = "# Pitch Deck Brandstoria\n\nTarget audience: **Gen Z**.\n- Channel: TikTok\n- Budget: Rp 50 Juta"
    res_docx = ming.execute_tool("buat_docx", {"path": f"Artifact/{today}/pitch_test.docx", "konten_markdown": md_content, "judul": "Pitch Deck"})
    assert "Dokumen Word (.docx) berhasil dibuat" in res_docx
    docx_file = ROOT / "Artifact" / today / "pitch_test.docx"
    assert docx_file.exists()
    assert docx_file.stat().st_size > 5000

    # 2. Test baca_file on docx
    read_docx = ming.execute_tool("baca_file", {"path": f"Artifact/{today}/pitch_test.docx"})
    assert "Pitch Deck" in read_docx
    assert "Target audience: Gen Z." in read_docx

    # 3. Test buat_xlsx tool
    csv_content = "Bulan,Target Leads,Biaya\nJanuari,1200,15000000\nFebruari,1500,18000000\nMaret,2100,22000000"
    res_xlsx = ming.execute_tool("buat_xlsx", {"path": f"Artifact/{today}/leads_test.xlsx", "data": csv_content, "nama_sheet": "Leads Q1"})
    assert "Spreadsheet Excel (.xlsx) berhasil dibuat" in res_xlsx
    xlsx_file = ROOT / "Artifact" / today / "leads_test.xlsx"
    assert xlsx_file.exists()
    assert xlsx_file.stat().st_size > 4000

    # 4. Test baca_file on xlsx
    read_xlsx = ming.execute_tool("baca_file", {"path": f"Artifact/{today}/leads_test.xlsx"})
    assert "Bulan | Target Leads | Biaya" in read_xlsx
    assert "Januari | 1200 | 15000000" in read_xlsx

    # 5. Test tulis_file with .docx and .xlsx extensions auto-compiling
    tulis_doc_res = ming.execute_tool("tulis_file", {"path": "auto_doc_test.docx", "content": "# Auto Word\n\nIsi paragraf otomatis."})
    assert "Tersimpan" in tulis_doc_res
    assert (ROOT / "Artifact" / today / "auto_doc_test.docx").exists()

    tulis_xls_res = ming.execute_tool("tulis_file", {"path": "auto_sheet_test.xlsx", "content": "Col1,Col2\nA,100\nB,200"})
    assert "Tersimpan" in tulis_xls_res
    assert (ROOT / "Artifact" / today / "auto_sheet_test.xlsx").exists()

    # 6. Test dashboard preview and download for docx & xlsx
    app = create_app(rt)
    client = TestClient(app)
    client.post("/login", data={"password": st.dashboard_password}, follow_redirects=False)
    cookie = client.cookies.get("sess")

    # Preview Word in browser
    r_view_docx = client.get(f"/artifacts/view/{today}/pitch_test.docx", cookies={"sess": cookie})
    assert r_view_docx.status_code == 200
    assert "Dokumen Microsoft Word (.docx)" in r_view_docx.text
    assert "Pitch Deck" in r_view_docx.text

    # Download Word
    r_dl_docx = client.get(f"/artifacts/download/{today}/pitch_test.docx", cookies={"sess": cookie})
    assert r_dl_docx.status_code == 200
    assert len(r_dl_docx.content) == docx_file.stat().st_size

    # Preview Excel in browser
    r_view_xlsx = client.get(f"/artifacts/view/{today}/leads_test.xlsx", cookies={"sess": cookie})
    assert r_view_xlsx.status_code == 200
    assert "Spreadsheet Microsoft Excel (.xlsx)" in r_view_xlsx.text
    assert "Target Leads" in r_view_xlsx.text

    # Download Excel
    r_dl_xlsx = client.get(f"/artifacts/download/{today}/leads_test.xlsx", cookies={"sess": cookie})
    assert r_dl_xlsx.status_code == 200
    assert len(r_dl_xlsx.content) == xlsx_file.stat().st_size

    print("test_office_docx_and_xlsx passed")


if __name__ == "__main__":
    try:
        test_get_daily_artifact_dir()
        test_tools_artifact_storage()
        test_workflow_artifact_physical_file()
        test_dashboard_artifacts_endpoints()
        test_orchestrator_file_permissions()
        test_office_docx_and_xlsx()
        print("ALL ARTIFACT, PERMISSION & OFFICE DOCS TESTS PASSED SUCCESSFULLY!")
    finally:
        st = Settings.from_env()
        today = datetime.now(ZoneInfo(st.timezone)).strftime("%Y-%m-%d")
        daily = ROOT / "Artifact" / today
        if daily.exists():
            for p in list(daily.glob("*test*.*")) + list(daily.glob("C-*_creative_brief_*.*")):
                try:
                    p.unlink()
                except Exception:
                    pass
        for wsf in (ROOT / "agents").glob("*/workspace/*test*.*"):
            try:
                wsf.unlink()
            except Exception:
                pass


