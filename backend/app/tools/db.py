"""query_db: read-only SELECTs against the sandbox company database."""
import json
import sqlite3

from ..config import settings
from .errors import ToolError

MAX_ROWS = 100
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
    return sqlite3.connect(f"{db_path().resolve().as_uri()}?mode=ro", uri=True)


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


def query_db(args: dict) -> str:
    sql = str(args.get("query") or args.get("sql") or "")
    _, read_only = inspect(sql)
    if not read_only:
        raise ToolError("only SELECT queries are allowed")
    conn = _connect()
    conn.row_factory = sqlite3.Row
    try:
        rows = [dict(r) for r in conn.execute(sql).fetchmany(MAX_ROWS)]
    except (sqlite3.Error, sqlite3.Warning) as exc:
        raise ToolError(f"query failed: {exc}") from exc
    finally:
        conn.close()
    return json.dumps(rows)
