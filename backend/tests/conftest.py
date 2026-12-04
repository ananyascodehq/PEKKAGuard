import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import BASE_DIR, settings
from app.guard import llm
from app.main import app


@pytest.fixture
def client(tmp_path: Path, monkeypatch):
    """Fresh DB + a private copy of the sandbox for every test."""
    sandbox = tmp_path / "sandbox"
    shutil.copytree(BASE_DIR / "sandbox", sandbox,
                    ignore=shutil.ignore_patterns("company.db", "mail_*.json"))
    monkeypatch.setattr(settings, "sandbox_dir", sandbox)
    monkeypatch.setattr(settings, "db_path", str(tmp_path / "guard.db"))
    monkeypatch.setattr(settings, "llm_enabled", False)  # offline by default; LLM tests stub Ollama
    llm.reset()
    with TestClient(app) as c:
        yield c


@pytest.fixture
def auth(client):
    def make(role="support", agent_id="support-bot"):
        tok = client.post("/api/auth/token", json={"agent_id": agent_id, "role": role}).json()["token"]
        return {"Authorization": f"Bearer {tok}"}
    return make


@pytest.fixture
def check(client, auth):
    def run(tool, args, role="support", source="user", session_id="ses_t"):
        r = client.post("/api/guard/check", headers=auth(role),
                        json={"session_id": session_id, "tool": tool, "args": args,
                              "source": source, "user_request": "test"})
        assert r.status_code == 200, r.text
        return r.json()
    return run
