"""Hash-chained, append-only audit log: hash = sha256(prev_hash + canonical_json(event))."""
import hashlib
import json
import sqlite3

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


def chain_hash(prev_hash: str, event: GuardEvent) -> str:
    return hashlib.sha256((prev_hash + canonical(event)).encode("utf-8")).hexdigest()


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
    with db() as c:
        rows = c.execute("SELECT event_id, data, hash, prev_hash FROM audit ORDER BY seq").fetchall()
    expected_prev = GENESIS
    for r in rows:
        try:
            event = GuardEvent.model_validate_json(r["data"])
            intact = r["prev_hash"] == expected_prev and chain_hash(r["prev_hash"], event) == r["hash"]
        except ValueError:
            intact = False
        if not intact:
            return AuditVerifyResponse(valid=False, total=len(rows), broken_at=r["event_id"])
        expected_prev = r["hash"]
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
