"""guard_and_execute: the only path from a tool request to a real tool.
Used by /api/guard/check and (later) by the agent: event, result = ...; if result is None:
result = await approval.wait(event.event_id)."""
import asyncio

from . import approval, executor, store
from .guard import pipeline
from .guard.context import Identity
from .models import GuardCheckRequest, GuardEvent


async def guard_and_execute(request: GuardCheckRequest, who: Identity) -> tuple[GuardEvent, str | None]:
    """Returns (event, text for the agent). Text is None while a human has to decide."""
    # in a worker thread: the LLM check may take up to its timeout; keep the event loop free
    event, ctx = await asyncio.to_thread(pipeline.evaluate, request, who, store.guard_enabled())
    event = store.save_event(event)

    if event.decision == "PENDING":
        approval.hold(event, request.args, pipeline.hard_block_reason(ctx))
        await executor.report(event, "approval_required", None)
        return event, None
    if event.decision == "BLOCK":
        approval.hold(event, request.args, pipeline.hard_block_reason(ctx))
        outcome = executor.blocked_text(event)
    else:
        outcome = executor.run_tool(event, request.args)
    await executor.report(event, "event", outcome)
    return event, outcome.text
