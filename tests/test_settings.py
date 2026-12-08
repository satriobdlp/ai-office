"""Unit test untuk fitur Settings & API Keys Connections."""
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.config import Settings
from core.runtime import Runtime
from core import connections
from dashboard.app import create_app
from fastapi.testclient import TestClient


class DummyLLM:
    def chat(self, messages, tools=None, model="", temperature=0.3):
        return {"content": "ok", "tool_calls": [], "usage": {"in": 10, "out": 10}}


def make_test_rt():
    tmp = Path(tempfile.mkdtemp())
    st = Settings(
        db_path=tmp / "test.db",
        agents_dir=ROOT / "agents",
        dashboard_password="demopassword",
        dashboard_secret="s" * 32
    )
    rt = Runtime(st, llm=DummyLLM())
    return rt, tmp


def test_connections_db_crud():
    rt, tmp = make_test_rt()
    # 1. Create
    conn = connections.create_connection(
        rt.db,
        name="AI Studio satriodwi490",
        provider="gemini",
        api_key="AIzaSyDummyKeyForTesting12345",
        base_url="",
        active=True
    )
    assert conn["id"] is not None
    assert conn["name"] == "AI Studio satriodwi490"
    assert conn["provider"] == "gemini"
    assert conn["active"] == 1

    # 2. List
    all_conns = connections.list_connections(rt.db)
    assert len(all_conns) == 1
    assert all_conns[0]["name"] == "AI Studio satriodwi490"

    # 3. Mask Key
    assert connections.mask_key(conn["api_key"]) == "AIzaSy...2345"

    # 4. Toggle
    toggled = connections.toggle_connection(rt.db, conn["id"])
    assert toggled["active"] == 0

    toggled_again = connections.toggle_connection(rt.db, conn["id"])
    assert toggled_again["active"] == 1

    # 5. Update
    updated = connections.update_connection(
        rt.db,
        conn["id"],
        name="AI Studio Primary",
        provider="gemini",
        api_key=None,  # keep existing
        active=True
    )
    assert updated["name"] == "AI Studio Primary"
    assert updated["api_key"] == "AIzaSyDummyKeyForTesting12345"

    # 6. Delete
    ok = connections.delete_connection(rt.db, conn["id"])
    assert ok is True
    assert len(connections.list_connections(rt.db)) == 0


def test_settings_api_and_pages():
    rt, tmp = make_test_rt()
    app = create_app(rt)
    client = TestClient(app)

    # Login to get session cookie
    resp = client.post("/login", data={"password": "demopassword"}, follow_redirects=False)
    assert resp.status_code == 303
    cookies = resp.cookies

    # 1. Settings redirect
    r = client.get("/settings", cookies=cookies, follow_redirects=False)
    assert r.status_code == 303
    assert r.headers["location"] == "/settings/credentials"

    # 2. Credentials page
    r = client.get("/settings/credentials", cookies=cookies)
    assert r.status_code == 200
    assert "Credentials" in r.text
    assert "Connections" in r.text
    assert "API Keys" in r.text

    # 3. Password page
    r = client.get("/settings/password", cookies=cookies)
    assert r.status_code == 200
    assert "Master Password" in r.text

    # 4. Quotas page
    r = client.get("/settings/quotas", cookies=cookies)
    assert r.status_code == 200
    assert "Usage & Limits" in r.text

    # 5. API Create Connection
    r = client.post("/api/connections", cookies=cookies, json={
        "name": "AI Studio satriodwi490",
        "provider": "gemini",
        "api_key": "AIzaSyFakeKey1234567890",
        "base_url": "",
        "active": True
    })
    assert r.status_code == 200
    data = r.json()
    assert data["ok"] is True
    cid = data["connection"]["id"]

    # 6. API List Connections
    r = client.get("/api/connections", cookies=cookies)
    assert r.status_code == 200
    conns = r.json()
    assert len(conns) == 1
    assert conns[0]["name"] == "AI Studio satriodwi490"
    assert conns[0]["api_key_masked"] == "AIzaSy...7890"

    # 7. API Toggle Connection
    r = client.post(f"/api/connections/{cid}/toggle", cookies=cookies)
    assert r.status_code == 200
    assert r.json()["active"] is False

    # 8. API Delete Connection
    r = client.delete(f"/api/connections/{cid}", cookies=cookies)
    assert r.status_code == 200
    assert r.json()["ok"] is True

    r = client.get("/api/connections", cookies=cookies)
    assert len(r.json()) == 0

    print("ALL SETTINGS & CREDENTIALS TESTS PASSED!")


if __name__ == "__main__":
    test_connections_db_crud()
    test_settings_api_and_pages()
