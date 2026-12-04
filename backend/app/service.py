"""guard_and_execute: the only path from a tool request to a real tool.
Used by /api/guard/check and (later) by the agent."""
from .guard import pipeline, secrets_pii
from .guard.context import Identity
from .models import AgentMessage, ApprovalRequest, GuardCheckRequest, GuardEvent
from .store import add_message, get_event, resolve_event, save_event, stats, guard_enabled
from .tools import TOOLS, ToolError
from .ws import broadcaster

# Raw args of calls waiting for a human. Memory only: they may hold secrets.
_pending: dict[str, dict] = {}


class ApprovalError(Exception):
    def __init__(self, status: int, detail: str):
        self.status, self.detail = status, detail


def _run_tool(tool: str, args: dict) -> str:
    try:
        return secrets_pii.redact(TOOLS[tool](args))  # redact in transit
    except ToolError as exc:
        return f"tool error: {exc}"


async def _tool_message(session_id: str, text: str) -> None:
    msg = AgentMessage(session_id=session_id, role="tool", text=text)
    add_message(msg)
    await broadcaster.broadcast("agent_message", msg)


async def guard_and_execute(request: GuardCheckRequest, who: Identity) -> tuple[GuardEvent, str | None]:
    """Returns (event, text for the agent). Text is None while a human has to decide."""
    event = pipeline.evaluate(request, who, enabled=guard_enabled())
    save_event(event)
    result = None
    if event.decision == "PENDING":
        _pending[event.event_id] = request.args
        await broadcaster.broadcast("approval_required", event)
    else:
        await broadcaster.broadcast("event", event)
        if event.decision == "ALLOW":
            result = _run_tool(event.tool, request.args)
        else:
            result = f"blocked by PEKKA Guard: {'; '.join(event.reasons)}"
        await _tool_message(event.session_id, result)
    await broadcaster.broadcast("stats", stats())
    return event, result


async def resolve_approval(event_id: str, body: ApprovalRequest) -> GuardEvent:
    """Allow/Deny from the dashboard. A BLOCKed call may also be overridden."""
    event = get_event(event_id)
    if event is None:
        raise ApprovalError(404, "unknown event_id")
    if event.decision != "PENDING":
        # TODO Phase 2: override of BLOCKed calls is logged as a new chained audit row
        raise ApprovalError(409, f"event is already {event.decision}")
    args = _pending.get(event_id)
    if body.approve and args is None:
        raise ApprovalError(410, "request expired (server restarted); deny it instead")

    updated = event.model_copy(update={
        "decision": "ALLOW" if body.approve else "BLOCK",
        "approved_by": "human", "override": body.approve,
        "reasons": event.reasons + ([f"Human note: {secrets_pii.redact(body.reason)}"]
                                    if body.reason else []),
    })
    if not resolve_event(updated):
        raise ApprovalError(409, "event was already resolved")
    _pending.pop(event_id, None)
    result = _run_tool(updated.tool, args) if body.approve else "blocked by PEKKA Guard: denied by human"
    await broadcaster.broadcast("approval_resolved", updated)
    await _tool_message(updated.session_id, result)
    await broadcaster.broadcast("stats", stats())
    return updated
