"""Unit test for Command Bar, Planner/Build modes, and Drawer Chat API."""
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.config import Settings
from core.runtime import Runtime
from dashboard.app import create_app
from fastapi.testclient import TestClient


class MockLLM:
    def __init__(self):
        self.last_messages = []

    def chat(self, messages, tools=None, model="", temperature=0.3):
        self.last_messages = list(messages)
        # Check last message content
        last_content = messages[-1].get("content", "")
        if "[MODE: PLAN]" in last_content:
            reply = "Plan drafted: 1. Research audience with SEMAR, 2. Draft copy with NALA. Ready to switch to BUILD mode?"
        elif "[MODE: BUILD]" in last_content:
            reply = "Executing now! Task delegated to semar: research target audience. Deliverable saved at vault/Campaigns/Draft.md"
        else:
            reply = "Standard agent response."
        return {"content": reply, "tool_calls": [], "usage": {"in": 15, "out": 25}}


def make_test_app():
    tmp = Path(tempfile.mkdtemp())
    agents_dir = ROOT / "agents"
    if not (agents_dir / "ming").exists():
        test_agents = tmp / "agents"
        test_agents.mkdir(parents=True, exist_ok=True)
        ming_dir = test_agents / "ming"
        ming_dir.mkdir(parents=True, exist_ok=True)
        (ming_dir / "config.yaml").write_text("name: ming\ntitle: Ming — Creative Orchestrator\nrole: orchestrator\ndivision: brandstoria\nmodel: gemini:mock\n", encoding="utf-8")
        (ming_dir / "SOUL.md").write_text("You are Ming", encoding="utf-8")
        (ming_dir / "MEMORY.md").write_text("", encoding="utf-8")
        agents_dir = test_agents
    st = Settings(
        db_path=tmp / "test.db",
        agents_dir=agents_dir,
        dashboard_password="testpassword",
        dashboard_secret="s" * 32,
    )
    mock_llm = MockLLM()
    rt = Runtime(st, llm=mock_llm)
    app = create_app(rt)
    client = TestClient(app)
    # Auth cookie
    client.post("/login", data={"password": "testpassword"})
    return client, rt, mock_llm


def test_office_renders_command_bar():
    client, rt, llm = make_test_app()
    res = client.get("/office")
    assert res.status_code == 200
    html = res.text
    assert 'id="cmdbar"' in html
    assert 'id="mode-toggle"' in html
    assert 'id="btn-mode-plan"' in html
    assert 'id="btn-mode-build"' in html
    assert 'id="cmd-target"' in html
    assert 'id="cmd-input"' in html
    assert 'id="cmd-send"' in html
    assert 'id="cmd-drawer-toggle"' in html
    assert 'id="chat-drawer"' in html
    assert 'id="drawer-log"' in html
    assert 'id="drawer-input"' in html
    assert 'id="drawer-send-btn"' in html
    assert 'office.js?v=' in html


def test_api_chat_plan_mode():
    client, rt, llm = make_test_app()
    payload = {
        "message": "We need to launch a new eco-friendly water bottle line.",
        "mode": "plan"
    }
    res = client.post("/api/chat/ming", json=payload)
    assert res.status_code == 200
    data = res.json()
    assert data["mode"] == "plan"
    assert data["raw_message"] == payload["message"]
    assert "Plan drafted" in data["text"]

    # Verify the LLM received the [MODE: PLAN] instruction envelope
    user_msgs = [m for m in llm.last_messages if m.get("role") == "user"]
    assert len(user_msgs) > 0
    assert "[MODE: PLAN]" in user_msgs[-1]["content"]
    assert "Do NOT delegate tasks to team members yet" in user_msgs[-1]["content"]
    assert payload["message"] in user_msgs[-1]["content"]


def test_api_chat_build_mode():
    client, rt, llm = make_test_app()
    payload = {
        "message": "Proceed with eco-friendly bottle launch.",
        "mode": "build"
    }
    res = client.post("/api/chat/ming", json=payload)
    assert res.status_code == 200
    data = res.json()
    assert data["mode"] == "build"
    assert "Executing now" in data["text"]
    assert "Task delegated to semar" in data["text"]

    # Verify the LLM received the [MODE: BUILD] instruction envelope
    user_msgs = [m for m in llm.last_messages if m.get("role") == "user"]
    assert len(user_msgs) > 0
    assert "[MODE: BUILD]" in user_msgs[-1]["content"]
    assert "delegate the necessary sub-tasks" in user_msgs[-1]["content"].lower()
    assert payload["message"] in user_msgs[-1]["content"]


def test_api_history_cleans_prompt_envelope():
    client, rt, llm = make_test_app()
    msg = "Please plan out the marketing strategy."
    client.post("/api/chat/ming", json={"message": msg, "mode": "plan"})

    res = client.get("/api/history/ming")
    assert res.status_code == 200
    history = res.json()
    assert len(history) >= 2
    # Find user message
    user_entry = next((h for h in history if h["role"] == "user"), None)
    assert user_entry is not None
    # Envelope [MODE: PLAN] must be stripped so the user only sees their clean input!
    assert user_entry["content"] == msg
    assert "[MODE: PLAN]" not in user_entry["content"]


def test_api_reset_clears_history():
    client, rt, llm = make_test_app()
    client.post("/api/chat/ming", json={"message": "Hello", "mode": "plan"})
    hist_before = client.get("/api/history/ming").json()
    assert len(hist_before) > 0

    res = client.post("/api/reset/ming")
    assert res.status_code == 200
    assert res.json()["ok"] is True

    hist_after = client.get("/api/history/ming").json()
    assert len(hist_after) == 0


if __name__ == "__main__":
    test_office_renders_command_bar()
    print("test_office_renders_command_bar passed")
    test_api_chat_plan_mode()
    print("test_api_chat_plan_mode passed")
    test_api_chat_build_mode()
    print("test_api_chat_build_mode passed")
    test_api_history_cleans_prompt_envelope()
    print("test_api_history_cleans_prompt_envelope passed")
    test_api_reset_clears_history()
    print("test_api_reset_clears_history passed")
    print("ALL PLANNER & COMMAND BAR TESTS PASSED SUCCESSFULLY!")
