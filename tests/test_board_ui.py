"""Test verification for the redesigned Papan (Board) Calendar & Task List UI."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.config import Settings
from core.runtime import Runtime
from dashboard.app import create_app
from fastapi.testclient import TestClient

def test_board_redesign():
    st = Settings(dashboard_password="demo", office_view_token="test-view-token-12345")
    rt = Runtime(settings=st)
    app = create_app(rt)
    client = TestClient(app)

    res = client.get("/office/v/test-view-token-12345/board")
    assert res.status_code == 200, f"Expected 200, got {res.status_code}"
    html = res.text

    # Verify Calendar Grid and day badge elements
    assert "cal-grid" in html
    assert "day-tasks-badge" in html
    assert "cal-day" in html

    # Verify Pastel color definitions
    assert "pastel-blue" in html
    assert "pastel-yellow" in html
    assert "pastel-green" in html
    assert "pastel-coral" in html
    assert "pastel-purple" in html

    # Verify Right-Side Panel structure
    assert "board-aside" in html
    assert "sel-tasks-list" in html
    assert "sel-date-title" in html
    assert "task-item-card" in html
    assert "task-icon-box" in html
    assert "aside-tabs" in html

    print("ALL BOARD REDESIGN TESTS PASSED SUCCESSFULLY!")

if __name__ == "__main__":
    test_board_redesign()
