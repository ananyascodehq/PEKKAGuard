from fastapi.testclient import TestClient

from app.main import app


def test_all_stub_endpoints():
    with TestClient(app) as c:
        assert c.get("/health").json() == {"status": "ok"}
        tok = c.post("/api/auth/token", json={"agent_id": "support-bot", "role": "support"})
        assert tok.json()["token"]
        g = c.post("/api/guard/check", json={"session_id": "ses_x", "tool": "read_file",
                                             "args": {"path": "secrets.env"}, "source": "document"})
        assert g.json()["decision"] == "BLOCK"
        assert c.post("/api/agent/run", json={"prompt": "hi"}).json()["session_id"]
        assert c.post("/api/approvals/evt_02", json={"approve": True}).json()["override"] is True
        assert len(c.get("/api/events").json()) == 3
        assert len(c.get("/api/events?session_id=ses_02").json()) == 1
        assert len(c.get("/api/sessions").json()) == 2
        assert c.get("/api/sessions/ses_01/replay").json()["messages"]
        assert len(c.get("/api/audit").json()) == 3
        assert c.get("/api/audit/verify").json()["valid"] is True
        assert "support" in c.get("/api/policies").json()
        assert c.get("/api/quarantine").json()
        assert c.get("/api/stats").json()["total"] == 3
        assert c.put("/api/settings", json={"guard_enabled": False}).json() == {"guard_enabled": False}


def test_websocket_broadcast():
    with TestClient(app) as c:
        with c.websocket_connect("/ws/events") as ws:
            c.post("/api/dev/emit/ask")
            msg = ws.receive_json()
            assert msg["type"] == "approval_required"
            assert msg["data"]["tool"] == "send_email"
