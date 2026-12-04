"""SQLite setup. Events are stored as JSON blobs; the hash chain lives in audit.py."""
import sqlite3
from contextlib import contextmanager

from .config import settings

SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
    seq         INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id    TEXT UNIQUE NOT NULL,
    session_id  TEXT NOT NULL,
    timestamp   TEXT NOT NULL,
    decision    TEXT NOT NULL,
    data        TEXT NOT NULL,      -- full GuardEvent JSON
    hash        TEXT NOT NULL,
    prev_hash   TEXT NOT NULL,
    asked       INTEGER NOT NULL DEFAULT 0,  -- ever waited for a human
    latency_ms  REAL NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_events_session ON events(session_id);

CREATE TABLE IF NOT EXISTS sessions (
    session_id  TEXT PRIMARY KEY,
    prompt      TEXT NOT NULL,
    started_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS messages (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id  TEXT NOT NULL,
    role        TEXT NOT NULL,
    text        TEXT NOT NULL,
    snippet     TEXT,
    source_name TEXT,
    tone        TEXT,
    timestamp   TEXT
);

-- flagged content hashes ("<sha256>") and attacker domains ("domain:<name>"), across sessions
CREATE TABLE IF NOT EXISTS quarantine (
    hash        TEXT PRIMARY KEY,
    source_name TEXT NOT NULL,
    flagged_at  TEXT NOT NULL,
    reason      TEXT NOT NULL,
    event_id    TEXT,              -- the read that first flagged it (origin proof)
    snippet     TEXT
);

-- append-only, hash-chained: one row per state change of an event
CREATE TABLE IF NOT EXISTS audit (
    seq         INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id    TEXT NOT NULL,
    data        TEXT NOT NULL,      -- GuardEvent JSON at that moment
    hash        TEXT NOT NULL,
    prev_hash   TEXT NOT NULL
);

-- every piece of content the agent read, tagged with its source (check 4)
CREATE TABLE IF NOT EXISTS session_sources (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id  TEXT NOT NULL,
    event_id    TEXT NOT NULL,
    source_name TEXT NOT NULL,
    source_type TEXT NOT NULL,
    trusted     INTEGER NOT NULL,
    flagged     INTEGER NOT NULL,
    snippet     TEXT,
    location    TEXT,
    techniques  TEXT NOT NULL,
    sha256      TEXT NOT NULL,
    created_at  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_sources_session ON session_sources(session_id);

CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(settings.db_file, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


@contextmanager
def db():
    conn = get_conn()
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


# columns added after a table first shipped: (table, column, type)
MIGRATIONS = [("quarantine", "event_id", "TEXT"), ("quarantine", "snippet", "TEXT"),
              ("messages", "snippet", "TEXT"), ("messages", "source_name", "TEXT"),
              ("messages", "tone", "TEXT"), ("messages", "timestamp", "TEXT"),
              ("events", "asked", "INTEGER NOT NULL DEFAULT 0"),
              ("events", "latency_ms", "REAL NOT NULL DEFAULT 0")]

# fills a column added above from the rows already there
BACKFILL = {
    ("events", "asked"): "UPDATE events SET asked = 1 WHERE decision = 'PENDING' OR event_id IN"
                         " (SELECT event_id FROM audit WHERE json_extract(data, '$.decision') = 'PENDING')",
    ("events", "latency_ms"): "UPDATE events SET latency_ms = COALESCE(json_extract(data, '$.latency_ms'), 0)",
}


def init_db() -> None:
    with db() as conn:
        conn.executescript(SCHEMA)
        for table, column, kind in MIGRATIONS:  # upgrade a DB made by an older build
            have = {r["name"] for r in conn.execute(f"PRAGMA table_info({table})")}
            if column not in have:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {kind}")
                if backfill := BACKFILL.get((table, column)):
                    conn.execute(backfill)
