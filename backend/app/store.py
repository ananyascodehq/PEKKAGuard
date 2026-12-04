"""Reads and writes for events, sessions, messages and settings.
Every write of an event also appends a row to the hash-chained audit log (audit.py)."""
from . import audit
from .config import settings
from .db import db
from .models import AgentMessage, GuardEvent, SessionSummary, Stats


def save_event(ev: GuardEvent) -> GuardEvent:
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        ev = audit.append(c, ev)
        c.execute("INSERT OR IGNORE INTO sessions VALUES (?,?,?)",
                  (ev.session_id, ev.user_request, ev.timestamp))
        c.execute("INSERT INTO events (event_id, session_id, timestamp, decision, data, hash, prev_hash)"
                  " VALUES (?,?,?,?,?,?,?)",
                  (ev.event_id, ev.session_id, ev.timestamp, ev.decision, ev.model_dump_json(),
                   ev.hash, ev.prev_hash))
    return ev


def update_event(ev: GuardEvent, expected_decision: str) -> GuardEvent | None:
    """Change an event's decision, only if it is still `expected_decision` (no double-resolve)."""
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        row = c.execute("SELECT decision FROM events WHERE event_id=?", (ev.event_id,)).fetchone()
        if row is None or row["decision"] != expected_decision:
            return None
        ev = audit.append(c, ev)
        c.execute("UPDATE events SET decision=?, data=?, hash=?, prev_hash=? WHERE event_id=?",
                  (ev.decision, ev.model_dump_json(), ev.hash, ev.prev_hash, ev.event_id))
    return ev


def get_event(event_id: str) -> GuardEvent | None:
    with db() as c:
        row = c.execute("SELECT data FROM events WHERE event_id=?", (event_id,)).fetchone()
    return GuardEvent.model_validate_json(row["data"]) if row else None


def list_events(session_id: str | None = None) -> list[GuardEvent]:
    sql, params = "SELECT data FROM events", ()
    if session_id:
        sql, params = sql + " WHERE session_id=?", (session_id,)
    with db() as c:
        rows = c.execute(sql + " ORDER BY seq", params).fetchall()
    return [GuardEvent.model_validate_json(r["data"]) for r in rows]


def _asked_ids() -> set[str]:
    """Events that ever waited for a human (their first audit row was PENDING)."""
    with db() as c:
        rows = c.execute("SELECT DISTINCT event_id FROM audit"
                         " WHERE json_extract(data, '$.decision') = 'PENDING'").fetchall()
    return {r["event_id"] for r in rows}


def list_sessions() -> list[SessionSummary]:
    asked = _asked_ids()
    with db() as c:
        sessions = c.execute("SELECT session_id, prompt, started_at FROM sessions"
                             " ORDER BY started_at DESC").fetchall()
        events = c.execute("SELECT event_id, session_id, decision FROM events").fetchall()
    out = []
    for s in sessions:
        evs = [e for e in events if e["session_id"] == s["session_id"]]
        out.append(SessionSummary(
            **dict(s),
            blocked=sum(e["decision"] == "BLOCK" for e in evs),
            asked=sum(e["event_id"] in asked or e["decision"] == "PENDING" for e in evs),
            allowed=sum(e["decision"] == "ALLOW" for e in evs)))
    return out


def add_message(msg: AgentMessage) -> None:
    with db() as c:
        c.execute("INSERT INTO messages (session_id, role, text) VALUES (?,?,?)",
                  (msg.session_id, msg.role, msg.text))


def list_messages(session_id: str) -> list[AgentMessage]:
    with db() as c:
        rows = c.execute("SELECT session_id, role, text FROM messages WHERE session_id=? ORDER BY id",
                         (session_id,)).fetchall()
    return [AgentMessage(**dict(r)) for r in rows]


def stats() -> Stats:
    events = list_events()
    asked = _asked_ids()
    return Stats(
        total=len(events),
        allowed=sum(e.decision == "ALLOW" for e in events),
        asked=sum(e.event_id in asked or e.decision == "PENDING" for e in events),
        blocked=sum(e.decision == "BLOCK" for e in events),
        avg_latency_ms=round(sum(e.latency_ms for e in events) / len(events), 2) if events else 0.0,
        attacks_blocked_pct=0.0,  # filled in by run_eval.py (Phase 4)
    )


def guard_enabled() -> bool:
    with db() as c:
        row = c.execute("SELECT value FROM settings WHERE key='guard_enabled'").fetchone()
    return row["value"] == "1" if row else settings.guard_enabled


def set_guard_enabled(value: bool) -> None:
    with db() as c:
        c.execute("INSERT OR REPLACE INTO settings VALUES ('guard_enabled', ?)", ("1" if value else "0",))
