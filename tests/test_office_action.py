import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.config import Settings
from core.runtime import Runtime
from core.tools import all_tools
from dashboard.app import create_app
from fastapi.testclient import TestClient

def test_office_action():
    st = Settings.from_env()
    rt = Runtime(settings=st)
    tools = all_tools(ROOT / "plugins")

    assert "aksi_kantor" in tools
    ming_agent = rt.agents.get("ming")
    assert ming_agent is not None
    assert "aksi_kantor" in ming_agent.tools

    # Test Runtime trigger_office_action
    res = rt.trigger_office_action("ming", "kucing", "Main sama Mochi", 60)
    assert res["ok"] is True
    assert res["spot"] == "cat"
    assert res["agent"] == "ming"

    # Test t_aksi_kantor tool execution
    ctx = ming_agent.ctx
    tool_res = tools["aksi_kantor"].fn(ctx, {"lokasi": "kucing", "pesan": "Main sama Mochi"})
    assert "Mochi si kucing" in tool_res
    print("tool_res:", tool_res)

    # Test FastAPI endpoint with login
    app = create_app(rt)
    client = TestClient(app)
    client.post("/login", data={"password": st.dashboard_password})
    api_res = client.post("/api/office/action", json={"agent": "ming", "spot": "cat", "duration": 60})
    assert api_res.status_code == 200, f"Expected 200, got {api_res.status_code}: {api_res.text}"
    assert api_res.json()["ok"] is True
    assert api_res.json()["spot"] == "cat"

    print("ALL OFFICE ACTION TESTS PASSED SUCCESSFULLY!")

if __name__ == "__main__":
    test_office_action()
