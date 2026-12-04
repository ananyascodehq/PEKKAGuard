"""Reads and writes for events, sessions, messages and settings.
Every write of an event also appends a row to the hash-chained audit log (audit.py)."""
from datetime import datetime, timezone

from . import audit
from .config import settings
from .db import db
from .models import AgentMessage, GuardEvent, SessionSummary, Stats


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def save_event(ev: GuardEvent) -> GuardEvent:
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        ev = audit.append(c, ev)
        c.execute("INSERT OR IGNORE INTO sessions VALUES (?,?,?)",
                  (ev.session_id, ev.user_request, ev.timestamp))
        c.execute("INSERT INTO events (event_id, session_id, timestamp, decision, data, hash, prev_hash,"
                  " asked, latency_ms) VALUES (?,?,?,?,?,?,?,?,?)",
                  (ev.event_id, ev.session_id, ev.timestamp, ev.decision, ev.model_dump_json(),
                   ev.hash, ev.prev_hash, ev.decision == "PENDING", ev.latency_ms))
    audit.seal_head()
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
    audit.seal_head()
    return ev


def get_event(event_id: str) -> GuardEvent | None:
    with db() as c:
        row = c.execute("SELECT data FROM events WHERE event_id=?", (event_id,)).fetchone()
    return GuardEvent.model_validate_json(row["data"]) if row else None


def pending_events() -> list[GuardEvent]:
    with db() as c:
        rows = c.execute("SELECT data FROM events WHERE decision='PENDING' ORDER BY seq").fetchall()
    return [GuardEvent.model_validate_json(r["data"]) for r in rows]


def list_events(session_id: str | None = None) -> list[GuardEvent]:
    sql, params = "SELECT data FROM events", ()
    if session_id:
        sql, params = sql + " WHERE session_id=?", (session_id,)
    with db() as c:
        rows = c.execute(sql + " ORDER BY seq", params).fetchall()
    return [GuardEvent.model_validate_json(r["data"]) for r in rows]


# one grouped query each: both run often (stats after every call), so no loading rows into Python
SESSIONS_SQL = """
SELECT s.session_id, s.prompt, s.started_at,
       COUNT(CASE WHEN e.decision = 'BLOCK' THEN 1 END) AS blocked,
       COALESCE(SUM(e.asked), 0)                        AS asked,
       COUNT(CASE WHEN e.decision = 'ALLOW' THEN 1 END) AS allowed
FROM sessions s LEFT JOIN events e ON e.session_id = s.session_id
GROUP BY s.session_id
ORDER BY s.started_at DESC
"""
STATS_SQL = """
SELECT COUNT(*)                                       AS total,
       COUNT(CASE WHEN decision = 'ALLOW' THEN 1 END) AS allowed,
       COALESCE(SUM(asked), 0)                        AS asked,
       COUNT(CASE WHEN decision = 'BLOCK' THEN 1 END) AS blocked,
       ROUND(COALESCE(AVG(latency_ms), 0), 2)         AS avg_latency_ms
FROM events
"""


def list_sessions() -> list[SessionSummary]:
    with db() as c:
        rows = c.execute(SESSIONS_SQL).fetchall()
    return [SessionSummary(**dict(r)) for r in rows]


def add_message(msg: AgentMessage) -> AgentMessage:
    """Store a chat line (stamped with the time if it has none) and return it."""
    if not msg.timestamp:
        msg = msg.model_copy(update={"timestamp": now()})
    with db() as c:
        c.execute("INSERT INTO messages (session_id, role, text, snippet, source_name, tone, timestamp)"
                  " VALUES (?,?,?,?,?,?,?)", (msg.session_id, msg.role, msg.text, msg.snippet,
                                              msg.source_name, msg.tone, msg.timestamp))
    return msg


def list_messages(session_id: str) -> list[AgentMessage]:
    with db() as c:
        rows = c.execute("SELECT session_id, role, text, snippet, source_name, tone, timestamp"
                         " FROM messages WHERE session_id=? ORDER BY id", (session_id,)).fetchall()
    return [AgentMessage(**{k: v for k, v in dict(r).items() if v is not None}) for r in rows]


def stats() -> Stats:
    with db() as c:
        row = c.execute(STATS_SQL).fetchone()
    return Stats(**dict(row), attacks_blocked_pct=_attacks_caught_pct())


def _attacks_caught_pct() -> float:
    """From the last scripts/run_eval.py run (0 until it has been run)."""
    from . import evaluation  # local: evaluation imports the app for its in-process run
    results = evaluation.load()
    return float(results["attacks"]["caught_pct"]) if results else 0.0


def guard_enabled() -> bool:
    with db() as c:
        row = c.execute("SELECT value FROM settings WHERE key='guard_enabled'").fetchone()
    return row["value"] == "1" if row else settings.guard_enabled


def set_guard_enabled(value: bool) -> None:
    with db() as c:
        c.execute("INSERT OR REPLACE INTO settings VALUES ('guard_enabled', ?)", ("1" if value else "0",))
