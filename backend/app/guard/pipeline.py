"""Runs the checks in order, times each one, and builds the GuardEvent."""
import time
import uuid
from datetime import datetime, timezone

from ..models import CheckResult, GuardCheckRequest, GuardEvent
from . import damage, dataflow, identity, injection, risk, secrets_pii
from .context import Context, Identity

CHECKS = [("identity", identity.check), ("injection", injection.check),
          ("secrets", secrets_pii.check), ("dataflow", dataflow.check)]


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _run(name: str, fn, ctx: Context) -> tuple[bool, str, float]:
    start = time.perf_counter()
    try:
        passed, _, detail = fn(ctx)
    except Exception as exc:  # fail closed: a broken check must never wave a call through
        ctx.signal(f"{name}_error", 100, f"{name} check failed")
        passed, detail = False, f"check error: {type(exc).__name__}"
    return passed, detail, round((time.perf_counter() - start) * 1000, 2)


def evaluate(request: GuardCheckRequest, who: Identity, enabled: bool = True) -> tuple[GuardEvent, Context]:
    start = time.perf_counter()
    ctx = Context(request=request, identity=who)
    checks: list[CheckResult] = []
    score, decision, reasons = 0, "ALLOW", ["Guard is disabled"]

    if enabled:
        raw = [(name, *_run(name, fn, ctx)) for name, fn in CHECKS]
        # scores are assigned after all checks ran: check 4 can add points that check 2 owns
        for name, passed, detail, ms in raw:
            points = min(100, ctx.owned_points(name))
            extra = "; ".join(ctx.notes.get(name, []))
            checks.append(CheckResult(name=name, passed=passed and points == 0, score=points,
                                      detail="; ".join(filter(None, [detail, extra])), latency_ms=ms))
        t = time.perf_counter()
        score, decision = risk.check(ctx)
        checks.append(CheckResult(name="risk", passed=decision == "ALLOW", score=score,
                                  detail=f"score {score} -> {decision}",
                                  latency_ms=round((time.perf_counter() - t) * 1000, 2)))
        reasons = ctx.reasons + ([ctx.hard_block] if ctx.hard_block else [])

    event = GuardEvent(
        event_id=f"evt_{uuid.uuid4().hex[:10]}",
        session_id=request.session_id, timestamp=now(),
        agent_id=who.agent_id, role=who.role,
        user_request=secrets_pii.redact(request.user_request),
        tool=request.tool, args=secrets_pii.redact_obj(request.args), source=request.source,
        decision="PENDING" if decision == "ASK" else decision,
        risk=score, checks=checks, reasons=reasons,
        origin=ctx.origin if enabled and decision != "ALLOW" else None,
        damage_preview=damage.preview(ctx) if enabled else None,
        guard_off=not enabled,
        overridable=enabled and decision != "ALLOW" and hard_block_reason(ctx) is None,
        latency_ms=round((time.perf_counter() - start) * 1000, 2),
    )
    return event, ctx


def hard_block_reason(ctx: Context) -> str | None:
    if ctx.hard_block:
        return ctx.hard_block
    if "secret_exfil" in ctx.signals:
        return "Secret being sent to an external destination"
    return None
