"""Tags every piece of content the agent reads with its source, per session (check 4's memory)."""
from dataclasses import dataclass
from datetime import datetime, timezone
from fnmatch import fnmatchcase

from .config import settings
from .content import Analysis, ContentError, analyze, normalise
from .db import db
from .guard import llm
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


def analysis(path: str) -> tuple[str, Analysis] | None:
    """(sandbox-relative path, cached analysis) or None if unreadable."""
    try:
        target, rel = files.resolve_path(path)
        return rel, analyze(target)
    except (ToolError, ContentError, OSError):
        return None


def _llm_finding(result: Analysis, verdict) -> tuple[str, str]:
    """Locate the LLM's quote in the extracted text -> (snippet, location)."""
    quote = normalise(verdict.quote)
    lines = [ln for ln in result.text.splitlines() if ln.strip()]
    for n, line in enumerate(lines, 1):
        flat = normalise(line)
        if quote and (quote[:40] in flat or (len(flat) > 10 and flat in quote)):
            return line.strip(), f"line {n}"
    return (verdict.quote or verdict.reason or "flagged by local LLM")[:300], "LLM quote"


def inspect(path: str) -> SourceRecord | None:
    """Analyse a sandbox file without recording it. None if unreadable.
    Rules first; a cached local-LLM verdict can flag a file the rules passed."""
    found = analysis(path)
    if found is None:
        return None
    rel, result = found
    kind, trusted = classify(rel)
    first = result.findings[0] if result.findings else None
    rec = SourceRecord(
        event_id="", source_name=rel, source_type=kind, trusted=trusted, flagged=result.flagged,
        snippet=first.snippet if first else None, location=first.location if first else None,
        techniques=",".join(first.techniques) if first else "", sha256=result.sha256)
    verdict = llm.cached(result.sha256)
    if not rec.flagged and not trusted and verdict and verdict.suspicious:
        rec.flagged, rec.techniques = True, "llm"
        rec.snippet, rec.location = _llm_finding(result, verdict)
    return rec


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
