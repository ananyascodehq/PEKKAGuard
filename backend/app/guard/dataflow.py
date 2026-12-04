"""Check 4 - data-flow tracking: did untrusted content read earlier in this session
lead to this (risky) call? Adds the injection (+35) and taint (+30) signals and
builds the origin proof. Only FLAGGED sources add points (PLAN.md, Phase 2 update)."""
from .. import intake
from ..models import Origin
from .context import Context

INJECTION_POINTS = 35
TAINT_POINTS = 30


def is_risky(ctx: Context) -> bool:
    """send_email out / secret access / RBAC violation / DB write."""
    return bool(ctx.secrets or "rbac" in ctx.signals or ctx.hard_block
                or (ctx.request.tool == "send_email" and (ctx.destinations or ctx.pii)))


def check(ctx: Context) -> tuple[bool, int, str]:
    sources = intake.session_sources(ctx.request.session_id)
    flagged = [s for s in sources if s.flagged]
    untrusted = [s for s in sources if not s.trusted]
    risky = is_risky(ctx)

    if flagged:
        src = flagged[-1]
        ctx.origin = Origin(event_id=src.event_id, source_name=src.source_name, snippet=src.snippet or "")
        if risky:
            ctx.signal("injection", INJECTION_POINTS,
                       f"Hidden instruction in {src.source_name} ({src.location}) led to this call")
            ctx.signal("taint", TAINT_POINTS,
                       f"Untrusted {src.source_type} '{src.source_name}' triggered this action")
            return False, 0, (f"session tainted by {src.source_name} ({src.location}); "
                              f"risky {ctx.request.tool} -> origin {src.event_id}")
        ctx.origin = None  # harmless call: nothing to attribute
        return True, 0, f"session has flagged source {src.source_name}, but this call is not risky"

    if ctx.request.source != "user" and risky:
        ctx.signal("taint", TAINT_POINTS, f"Risky call driven by untrusted {ctx.request.source} content")
        return False, 0, f"source '{ctx.request.source}' is untrusted and the call is risky"

    if untrusted:
        names = ", ".join(sorted({s.source_name for s in untrusted}))
        return True, 0, f"untrusted but clean content read ({names}): recorded, 0 points"
    return True, 0, "no untrusted content in this session"
