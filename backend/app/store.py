"""Reads and writes for events, sessions, messages and settings.
The hash chain (audit.py) arrives in Phase 2; hash/prev_hash are empty until then."""
from .config import settings
from .db import db
from .models import AgentMessage, GuardEvent, SessionSummary, Stats


def save_event(ev: GuardEvent) -> None:
    with db() as c:
        c.execute("INSERT OR IGNORE INTO sessions VALUES (?,?,?)",
                  (ev.session_id, ev.user_request, ev.timestamp))
        c.execute("INSERT INTO events (event_id, session_id, timestamp, decision, data, hash, prev_hash)"
                  " VALUES (?,?,?,?,?,?,?)",
                  (ev.event_id, ev.session_id, ev.timestamp, ev.decision, ev.model_dump_json(),
                   ev.hash, ev.prev_hash))


def resolve_event(ev: GuardEvent) -> bool:
    """Write a decision onto a still-PENDING event. False if someone else already did."""
    with db() as c:
        cur = c.execute("UPDATE events SET decision=?, data=? WHERE event_id=? AND decision='PENDING'",
                        (ev.decision, ev.model_dump_json(), ev.event_id))
        return cur.rowcount == 1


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


def list_sessions() -> list[SessionSummary]:
    with db() as c:
        rows = c.execute(
            "SELECT s.session_id, s.prompt, s.started_at,"
            " COALESCE(SUM(e.decision='BLOCK'),0) blocked,"
            " COALESCE(SUM(e.decision IN ('ASK','PENDING')),0) asked,"
            " COALESCE(SUM(e.decision='ALLOW'),0) allowed"
            " FROM sessions s LEFT JOIN events e USING (session_id)"
            " GROUP BY s.session_id ORDER BY s.started_at DESC").fetchall()
    return [SessionSummary(**dict(r)) for r in rows]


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
    count = lambda *d: sum(e.decision in d for e in events)  # noqa: E731
    return Stats(
        total=len(events), allowed=count("ALLOW"), asked=count("ASK", "PENDING"),
        blocked=count("BLOCK"),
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
