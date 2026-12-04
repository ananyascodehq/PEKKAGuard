"""Runs the checks in order, times each one, and builds the GuardEvent."""
import time
import uuid
from datetime import datetime, timezone

from ..models import CheckResult, GuardCheckRequest, GuardEvent
from . import damage, identity, risk, secrets_pii
from .context import Context, Identity


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _timed(name: str, fn, ctx: Context) -> CheckResult:
    start = time.perf_counter()
    try:
        passed, score, detail = fn(ctx)
    except Exception as exc:  # fail closed: a broken check must never wave a call through
        ctx.signal(f"{name}_error", 100, f"{name} check failed")
        passed, score, detail = False, 100, f"check error: {type(exc).__name__}"
    return CheckResult(name=name, passed=passed, score=score, detail=detail,
                       latency_ms=round((time.perf_counter() - start) * 1000, 2))


def _pending_check(_: Context) -> tuple[bool, int, str]:
    return True, 0, "not enabled yet (Phase 2)"


def evaluate(request: GuardCheckRequest, who: Identity, enabled: bool = True) -> GuardEvent:
    start = time.perf_counter()
    ctx = Context(request=request, identity=who)
    checks: list[CheckResult] = []
    score, decision, reasons = 0, "ALLOW", ["Guard is disabled"]

    if enabled:
        checks = [
            _timed("identity", identity.check, ctx),
            _timed("injection", _pending_check, ctx),
            _timed("secrets", secrets_pii.check, ctx),
            _timed("dataflow", _pending_check, ctx),
        ]
        t = time.perf_counter()
        score, decision = risk.check(ctx)
        checks.append(CheckResult(name="risk", passed=decision == "ALLOW", score=score,
                                  detail=f"score {score} -> {decision}",
                                  latency_ms=round((time.perf_counter() - t) * 1000, 2)))
        reasons = ctx.reasons + ([ctx.hard_block] if ctx.hard_block else [])

    return GuardEvent(
        event_id=f"evt_{uuid.uuid4().hex[:10]}",
        session_id=request.session_id, timestamp=now(),
        agent_id=who.agent_id, role=who.role,
        user_request=secrets_pii.redact(request.user_request),
        tool=request.tool, args=secrets_pii.redact_obj(request.args), source=request.source,
        decision="PENDING" if decision == "ASK" else decision,
        risk=score, checks=checks, reasons=reasons,
        damage_preview=damage.preview(ctx),
        latency_ms=round((time.perf_counter() - start) * 1000, 2),
    )
