"""guard_and_execute: the only path from a tool request to a real tool.
Used by /api/guard/check and (later) by the agent: event, result = ...; if result is None:
result = await approval.wait(event.event_id)."""
import asyncio

from . import approval, executor, store
from .guard import pipeline
from .guard.context import Identity
from .models import GuardCheckRequest, GuardEvent


async def guard_and_execute(request: GuardCheckRequest, who: Identity, enabled: bool | None = None,
                            narrate: bool = True) -> tuple[GuardEvent, str | None]:
    """Returns (event, text for the agent). Text is None while a human has to decide.
    enabled: guard on/off for this call (default: the dashboard setting).
    narrate: send per-call outcome lines (role "system"); the agent turns this off and
    sends one summary at the end of its run instead."""
    enabled = store.guard_enabled() if enabled is None else enabled
    # in a worker thread: the LLM check may take up to its timeout; keep the event loop free
    event, ctx = await asyncio.to_thread(pipeline.evaluate, request, who, enabled)
    event = store.save_event(event)

    if event.decision == "PENDING":
        approval.hold(event, request.args, pipeline.hard_block_reason(ctx), narrate)
        await executor.report(event, "approval_required", None)
        return event, None
    if event.decision == "BLOCK":
        approval.hold(event, request.args, pipeline.hard_block_reason(ctx), narrate)
        outcome = executor.blocked_text(event, narrate)
    else:
        outcome = await asyncio.to_thread(executor.run_tool, event, request.args, narrate)
    await executor.report(event, "event", outcome)
    return event, outcome.text
