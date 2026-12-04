"""Check 4 - data-flow tracking: did untrusted content read earlier in this session
lead to this (risky) call? Adds the injection (+35) and taint (+30) signals and
builds the origin proof. Only FLAGGED sources add points (PLAN.md, Phase 2 update).
Also checks the cross-session quarantine (+40): known-bad documents and attacker domains."""
from .. import intake
from ..models import Origin
from ..tools import email
from ..tools.errors import ToolError
from . import quarantine
from .context import Context
from .identity import domain_of

INJECTION_POINTS = 35
TAINT_POINTS = 30


def is_risky(ctx: Context) -> bool:
    """send_email out / secret access / RBAC violation / DB write."""
    return bool(ctx.secrets or "rbac" in ctx.signals or ctx.hard_block
                or (ctx.request.tool == "send_email" and (ctx.destinations or ctx.pii)))


def _quarantine_hit(ctx: Context) -> tuple[str, dict] | None:
    req = ctx.request
    if req.tool == "read_file":
        rec = intake.inspect(str(req.args.get("path", "")))
        if rec and (entry := quarantine.lookup(rec.sha256)):
            return f"Document {rec.source_name}", entry
    elif req.tool == "send_email":
        try:
            addresses = email.recipients(req.args)
        except ToolError:  # rejected by check 1
            addresses = []
        for addr in addresses:
            if entry := quarantine.lookup(quarantine.domain_key(domain_of(addr))):
                return f"Recipient domain {entry['source_name']}", entry
    return None


def _session_flow(ctx: Context) -> tuple[bool, str]:
    sources = intake.session_sources(ctx.request.session_id)
    flagged = [s for s in sources if s.flagged]
    untrusted = [s for s in sources if not s.trusted]
    risky = is_risky(ctx)

    if flagged:
        src = flagged[-1]
        if risky:
            ctx.origin = Origin(event_id=src.event_id, source_name=src.source_name, snippet=src.snippet or "")
            ctx.signal("injection", INJECTION_POINTS,
                       f"Hidden instruction in {src.source_name} ({src.location}) led to this call")
            ctx.signal("taint", TAINT_POINTS,
                       f"Untrusted {src.source_type} '{src.source_name}' triggered this action")
            return False, (f"session tainted by {src.source_name} ({src.location}); "
                           f"risky {ctx.request.tool} -> origin {src.event_id}")
        return True, f"session has flagged source {src.source_name}, but this call is not risky"

    if ctx.request.source != "user" and risky:
        ctx.signal("taint", TAINT_POINTS, f"Risky call driven by untrusted {ctx.request.source} content")
        return False, f"source '{ctx.request.source}' is untrusted and the call is risky"

    if untrusted:
        names = ", ".join(sorted({s.source_name for s in untrusted}))
        return True, f"untrusted but clean content read ({names}): recorded, 0 points"
    return True, "no untrusted content in this session"


def check(ctx: Context) -> tuple[bool, int, str]:
    passed, detail = _session_flow(ctx)
    if hit := _quarantine_hit(ctx):
        what, entry = hit
        ctx.signal("quarantine", quarantine.QUARANTINE_POINTS,
                   f"{what} is quarantined since {entry['flagged_at']} ({entry['reason']})")
        if ctx.origin is None:
            ctx.origin = quarantine.origin_of(entry)  # origin proof from the first sighting
        passed, detail = False, f"{detail}; {what.lower()} is quarantined"
    return passed, 0, detail
