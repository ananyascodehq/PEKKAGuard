"""Tags every piece of content the agent reads with its source, per session (check 4's memory)."""
from dataclasses import dataclass
from datetime import datetime, timezone
from fnmatch import fnmatchcase

from .config import settings
from .content import ContentError, analyze
from .db import db
from .tools import files
from .tools.errors import ToolError


@dataclass
class SourceRecord:
    event_id: str
    source_name: str
    source_type: str        # document | web | email | plugin
    trusted: bool
    flagged: bool
    snippet: str | None     # first flagged line
    location: str | None
    techniques: str
    sha256: str


def classify(rel: str) -> tuple[str, bool]:
    """(source type, trusted) for a sandbox-relative path."""
    name = rel.lower().rsplit("/", 1)[-1]
    if name.endswith((".html", ".htm")):
        kind = "web"
    elif name.endswith(".eml") or "email" in name or name.startswith("mail_"):
        kind = "email"
    else:
        kind = "document"
    trusted = any(fnmatchcase(rel.lower(), p.strip().lower())
                  for p in settings.trusted_paths.split(",") if p.strip())
    return kind, trusted


def inspect(path: str) -> SourceRecord | None:
    """Analyse a sandbox file without recording it. None if unreadable."""
    try:
        target, rel = files.resolve_path(path)
        analysis = analyze(target)
    except (ToolError, ContentError, OSError):
        return None
    kind, trusted = classify(rel)
    first = analysis.findings[0] if analysis.findings else None
    return SourceRecord(
        event_id="", source_name=rel, source_type=kind, trusted=trusted, flagged=analysis.flagged,
        snippet=first.snippet if first else None, location=first.location if first else None,
        techniques=",".join(first.techniques) if first else "", sha256=analysis.sha256)


def record_read(session_id: str, event_id: str, path: str) -> SourceRecord | None:
    """Called after a read_file actually ran: the content is now in the agent's context."""
    rec = inspect(path)
    if rec is None:
        return None
    rec.event_id = event_id
    with db() as c:
        c.execute(
            "INSERT INTO session_sources (session_id, event_id, source_name, source_type, trusted,"
            " flagged, snippet, location, techniques, sha256, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (session_id, event_id, rec.source_name, rec.source_type, int(rec.trusted), int(rec.flagged),
             rec.snippet, rec.location, rec.techniques, rec.sha256,
             datetime.now(timezone.utc).isoformat()))
    return rec


def session_sources(session_id: str) -> list[SourceRecord]:
    with db() as c:
        rows = c.execute(
            "SELECT event_id, source_name, source_type, trusted, flagged, snippet, location,"
            " techniques, sha256 FROM session_sources WHERE session_id=? ORDER BY id",
            (session_id,)).fetchall()
    return [SourceRecord(**{**dict(r), "trusted": bool(r["trusted"]), "flagged": bool(r["flagged"])})
            for r in rows]
