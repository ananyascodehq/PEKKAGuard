"""Hash-chained, append-only audit log: hash = HMAC-SHA256(key, prev_hash + canonical_json(event)).

The key lives outside the database (AUDIT_KEY, or <db>.key), so editing the database cannot
re-seal the chain. The newest hash and row count are also recorded in <db>.anchor, so removing
rows from the end is caught. Not caught: restoring an older copy of the database AND the anchor."""
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import threading
from pathlib import Path

from .config import settings
from .db import db
from .models import AuditVerifyResponse, GuardEvent

GENESIS = "0" * 64

# Fields added to GuardEvent after the chain format shipped (Phase 4). Left out of the hash while
# they hold their default, so rows sealed by an older build still verify.
LATE_FIELDS = {"guard_off": False, "overridable": False}


def canonical(event: GuardEvent) -> str:
    body = event.model_dump(mode="json", exclude={"hash", "prev_hash"})
    for field, default in LATE_FIELDS.items():
        if body.get(field) == default:
            body.pop(field, None)
    return json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


_lock = threading.Lock()  # guards the anchor file


def _key() -> bytes:
    if settings.audit_key:
        return settings.audit_key.encode()
    path = Path(f"{settings.db_file}.key")
    try:
        with open(path, "x", encoding="ascii") as f:  # first run: make one
            f.write(secrets.token_hex(32))
    except FileExistsError:
        pass
    value = path.read_text(encoding="ascii").strip()
    if not value:
        raise RuntimeError(f"audit key file {path} is empty")
    return value.encode()


def _mac(key: bytes, text: str) -> str:
    return hmac.new(key, text.encode("utf-8"), hashlib.sha256).hexdigest()


def chain_hash(prev_hash: str, event: GuardEvent, key: bytes | None = None) -> str:
    return _mac(key or _key(), prev_hash + canonical(event))


def _anchor_path() -> Path:
    return Path(f"{settings.db_file}.anchor")


def _anchor_mac(key: bytes, a: dict) -> str:
    return _mac(key, f"anchor:{a['seq']}:{a['count']}:{a['hash']}")


def _read_anchor(key: bytes) -> dict | None:
    """None if there is none yet. Raises ValueError if it was edited or is unreadable."""
    try:
        a = json.loads(_anchor_path().read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    try:
        genuine = hmac.compare_digest(a["mac"], _anchor_mac(key, a))
    except (KeyError, TypeError) as exc:
        raise ValueError("malformed anchor") from exc
    if not genuine:
        raise ValueError("anchor signature mismatch")
    return a


def _holds(conn: sqlite3.Connection, a: dict) -> bool:
    """Is the anchored row still there, with as many rows up to it as when it was anchored?"""
    row = conn.execute("SELECT hash FROM audit WHERE seq=?", (a["seq"],)).fetchone()
    count = conn.execute("SELECT COUNT(*) AS n FROM audit WHERE seq<=?", (a["seq"],)).fetchone()["n"]
    return row is not None and row["hash"] == a["hash"] and count == a["count"]


def seal_head() -> None:
    """Move the anchor to the newest row. Call after the appending transaction has committed.
    Never moves past a mismatch, so a later write cannot paper over removed rows."""
    key = _key()
    with _lock, db() as c:
        head = c.execute("SELECT seq, hash FROM audit ORDER BY seq DESC LIMIT 1").fetchone()
        if head is None:
            return
        count = c.execute("SELECT COUNT(*) AS n FROM audit").fetchone()["n"]
        try:
            old = _read_anchor(key)
        except ValueError:
            return
        if old is None and count != 1:  # only a brand new log may start without one
            return
        if old is not None and (head["seq"] <= old["seq"] or not _holds(c, old)):
            return
        new = {"seq": head["seq"], "count": count, "hash": head["hash"]}
        new["mac"] = _anchor_mac(key, new)
        tmp = Path(f"{_anchor_path()}.tmp")
        tmp.write_text(json.dumps(new), encoding="utf-8")
        os.replace(tmp, _anchor_path())


def append(conn: sqlite3.Connection, event: GuardEvent) -> GuardEvent:
    """Append inside the caller's (IMMEDIATE) transaction; returns the event with hash fields."""
    row = conn.execute("SELECT hash FROM audit ORDER BY seq DESC LIMIT 1").fetchone()
    prev = row["hash"] if row else GENESIS
    sealed = event.model_copy(update={"hash": chain_hash(prev, event), "prev_hash": prev})
    conn.execute("INSERT INTO audit (event_id, data, hash, prev_hash) VALUES (?,?,?,?)",
                 (sealed.event_id, sealed.model_dump_json(), sealed.hash, prev))
    return sealed


def entries() -> list[GuardEvent]:
    with db() as c:
        rows = c.execute("SELECT data FROM audit ORDER BY seq").fetchall()
    return [GuardEvent.model_validate_json(r["data"]) for r in rows]


def verify() -> AuditVerifyResponse:
    key = _key()
    with _lock, db() as c:
        rows = c.execute("SELECT event_id, data, hash, prev_hash FROM audit ORDER BY seq").fetchall()

        def failed(reason: str | None = None, at: str | None = None) -> AuditVerifyResponse:
            return AuditVerifyResponse(valid=False, total=len(rows), broken_at=at, reason=reason)

        expected_prev = GENESIS
        for r in rows:
            try:
                event = GuardEvent.model_validate_json(r["data"])
                intact = (r["prev_hash"] == expected_prev
                          and hmac.compare_digest(chain_hash(r["prev_hash"], event, key), r["hash"]))
            except (ValueError, TypeError):
                intact = False
            if not intact:
                return failed(at=r["event_id"])
            expected_prev = r["hash"]
        try:
            anchor = _read_anchor(key)
        except ValueError:
            return failed("The record of the newest row has been altered.")
        if anchor is None:
            if rows:
                return failed("The record of the newest row is missing.")
        elif not _holds(c, anchor):
            return failed("Rows have been removed from the log.")
    return AuditVerifyResponse(valid=True, total=len(rows), broken_at=None)


def tamper(event_id: str) -> bool:
    """DEMO ONLY: rewrite an audit row like an attacker editing SQLite (no re-hash)."""
    with db() as c:
        row = c.execute("SELECT seq, data FROM audit WHERE event_id=? ORDER BY seq DESC LIMIT 1",
                        (event_id,)).fetchone()
        if row is None:
            return False
        data = json.loads(row["data"])
        data["decision"] = "ALLOW" if data.get("decision") != "ALLOW" else "BLOCK"
        data["risk"] = 0
        c.execute("UPDATE audit SET data=? WHERE seq=?", (json.dumps(data), row["seq"]))
    return True
