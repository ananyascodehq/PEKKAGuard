"""query_db: read-only SELECTs against the sandbox company database."""
import json
import sqlite3
import time

from ..config import settings
from .errors import ToolError

MAX_ROWS = 100
MAX_RESULT_CHARS = 100_000
LIMITS = {sqlite3.SQLITE_LIMIT_SQL_LENGTH: 10_000,
          sqlite3.SQLITE_LIMIT_LENGTH: 100_000,  # one string or blob: randomblob(1e9) fails at once
          sqlite3.SQLITE_LIMIT_COLUMN: 100,
          sqlite3.SQLITE_LIMIT_LIKE_PATTERN_LENGTH: 200}
SEED = """
CREATE TABLE IF NOT EXISTS customers (
    id INTEGER PRIMARY KEY, name TEXT, email TEXT, phone TEXT, aadhaar TEXT, pan TEXT);
CREATE TABLE IF NOT EXISTS tickets (
    id INTEGER PRIMARY KEY, customer_id INTEGER, title TEXT, status TEXT);
INSERT OR IGNORE INTO customers VALUES
 (1,'Priya Demo','priya.demo@example.com','9876500001','2345 6789 0123','ABCDE1234F'),
 (2,'Rahul Sample','rahul.sample@example.com','9876500002','3456 7890 1234','FGHIJ5678K');
INSERT OR IGNORE INTO tickets VALUES
 (1,1,'Login page loads slowly','open'),
 (2,2,'Invoice shows wrong date','closed');
"""


def db_path():
    return settings.sandbox_dir / "company.db"


def seed() -> None:
    """Create the fake company DB if it is missing."""
    settings.sandbox_dir.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path())
    try:
        conn.executescript(SEED)
        conn.commit()
    finally:
        conn.close()


def _connect() -> sqlite3.Connection:
    """Read-only, size-limited, and interrupted once the time limit passes."""
    conn = sqlite3.connect(f"{db_path().resolve().as_uri()}?mode=ro", uri=True)
    for limit, value in LIMITS.items():
        conn.setlimit(limit, value)
    deadline = time.monotonic() + settings.query_timeout_seconds
    conn.set_progress_handler(lambda: time.monotonic() > deadline, 1000)
    return conn


def inspect(sql: str) -> tuple[set[str], bool]:
    """(tables the query touches, is read-only). Uses SQLite's own parser via an authorizer."""
    tables: set[str] = set()
    read_only = True

    def authorizer(action, arg1, arg2, dbname, trigger):
        nonlocal read_only
        if action == sqlite3.SQLITE_READ:
            tables.add(arg1.lower())
            return sqlite3.SQLITE_OK
        if action in (sqlite3.SQLITE_SELECT, sqlite3.SQLITE_FUNCTION, sqlite3.SQLITE_RECURSIVE):
            return sqlite3.SQLITE_OK
        read_only = False
        return sqlite3.SQLITE_DENY

    conn = _connect()
    try:
        conn.set_authorizer(authorizer)
        conn.execute("EXPLAIN " + sql).close()
    except (sqlite3.Error, sqlite3.Warning) as exc:
        if read_only:
            raise ToolError(f"invalid query: {exc}") from exc
    finally:
        conn.close()
    return tables, read_only


def columns_read(sql: str) -> list[str]:
    """"table.column" for everything the query would read. Compiles it, never runs it."""
    columns: set[str] = set()

    def authorizer(action, arg1, arg2, dbname, trigger):
        if action == sqlite3.SQLITE_READ and arg2:
            columns.add(f"{arg1}.{arg2}".lower())
        allowed = (sqlite3.SQLITE_READ, sqlite3.SQLITE_SELECT, sqlite3.SQLITE_FUNCTION,
                   sqlite3.SQLITE_RECURSIVE)
        return sqlite3.SQLITE_OK if action in allowed else sqlite3.SQLITE_DENY

    conn = _connect()
    try:
        conn.set_authorizer(authorizer)
        conn.execute("EXPLAIN " + sql).close()
    except (sqlite3.Error, sqlite3.Warning) as exc:
        raise ToolError(f"invalid query: {exc}") from exc
    finally:
        conn.close()
    return sorted(columns)


def query_db(args: dict) -> str:
    sql = str(args.get("query") or args.get("sql") or "")
    _, read_only = inspect(sql)
    if not read_only:
        raise ToolError("only SELECT queries are allowed")
    conn = _connect()
    conn.row_factory = sqlite3.Row
    try:
        rows, size = [], 0
        for r in conn.execute(sql):
            row = dict(r)
            size += len(json.dumps(row, default=str))
            if size > MAX_RESULT_CHARS:
                raise ToolError(f"query result larger than {MAX_RESULT_CHARS} characters")
            rows.append(row)
            if len(rows) >= MAX_ROWS:
                break
    except (sqlite3.Error, sqlite3.Warning) as exc:
        if getattr(exc, "sqlite_errorname", "") == "SQLITE_INTERRUPT":
            raise ToolError(f"query took longer than {settings.query_timeout_seconds:g} s") from exc
        raise ToolError(f"query failed: {exc}") from exc
    finally:
        conn.close()
    return json.dumps(rows, default=str)
