"""Source quarantine: once a document is flagged, its content hash, and any external email
domain named in its hidden instruction, are remembered across sessions. The next time
either shows up it is flagged instantly (+40), with origin proof back to the first sighting."""
import re
from datetime import datetime, timezone

from ..config import settings
from ..db import db
from ..models import Origin, QuarantineEntry

QUARANTINE_POINTS = 40
EMAIL = re.compile(r"[\w.+-]{1,64}@([\w-]{1,63}(?:\.[\w-]{1,63}){1,8})")
# anyone can open an address here: remember the one address, not the whole provider
PUBLIC_MAIL = {"gmail.com", "googlemail.com", "outlook.com", "hotmail.com", "live.com", "yahoo.com",
               "icloud.com", "proton.me", "protonmail.com"}


def _internal() -> set[str]:
    return {d.strip().lower() for d in settings.internal_domains.split(",") if d.strip()}


def domain_key(domain: str) -> str:
    return f"domain:{domain.lower()}"


def recipient_key(address: str) -> str:
    domain = address.rsplit("@", 1)[-1].lower()
    return f"address:{address.lower()}" if domain in PUBLIC_MAIL else domain_key(domain)


def add_source(sha256: str, source_name: str, event_id: str, snippet: str | None,
               techniques: str) -> list[QuarantineEntry]:
    """Quarantine a flagged document and the external domains its instruction names.
    Returns only the entries that are new (already-quarantined ones are left as they were)."""
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    reason = f"Flagged ({techniques.replace(',', ' + ') or 'injection'})"
    rows = [(sha256, source_name, now, reason, event_id, snippet)]
    named = {recipient_key(m.group().rstrip(".")) for m in EMAIL.finditer(snippet or "")
             if m.group(1).lower() not in _internal()}
    for key in sorted(named):
        rows.append((key, key.split(":", 1)[1], now, f"Named in hidden instruction in {source_name}",
                     event_id, snippet))
    added = []
    with db() as c:
        for row in rows:
            cur = c.execute("INSERT OR IGNORE INTO quarantine (hash, source_name, flagged_at, reason,"
                            " event_id, snippet) VALUES (?,?,?,?,?,?)", row)
            if cur.rowcount:
                added.append(QuarantineEntry(hash=row[0], source_name=row[1], flagged_at=row[2],
                                             reason=row[3]))
    return added


def lookup(key: str) -> dict | None:
    with db() as c:
        row = c.execute("SELECT * FROM quarantine WHERE hash=?", (key,)).fetchone()
    return dict(row) if row else None


def origin_of(entry: dict) -> Origin | None:
    if not entry.get("event_id"):
        return None
    return Origin(event_id=entry["event_id"], source_name=entry["source_name"] if not
                  entry["hash"].startswith(("domain:", "address:")) else entry["reason"].rsplit(" in ", 1)[-1],
                  snippet=entry.get("snippet") or "")


def entries() -> list[QuarantineEntry]:
    with db() as c:
        rows = c.execute("SELECT hash, source_name, flagged_at, reason FROM quarantine"
                         " ORDER BY flagged_at DESC").fetchall()
    return [QuarantineEntry(**dict(r)) for r in rows]


def clear() -> int:
    with db() as c:
        return c.execute("DELETE FROM quarantine").rowcount
