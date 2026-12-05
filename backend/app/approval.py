"""ASK queue: PENDING calls wait for Allow/Deny (or time out to BLOCK after
settings.approval_timeout_seconds). Also handles one-click overrides of BLOCKs,
except hard blocks. Raw args stay in memory only: they may contain secrets."""
import asyncio
from collections import OrderedDict
from dataclasses import dataclass

from . import executor, store
from .config import settings
from .guard import secrets_pii
from .models import ApprovalRequest, GuardEvent

MAX_HELD = 500


@dataclass
class Held:
    args: dict
    hard_block: str | None
    narrate: bool = True


class ApprovalError(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status, self.detail = status, detail


_held: "OrderedDict[str, Held]" = OrderedDict()
_waiters: dict[str, asyncio.Future] = {}
_timers: dict[str, asyncio.Task] = {}


def hold(event: GuardEvent, args: dict, hard_block: str | None, narrate: bool = True) -> None:
    """Keep the args of a PENDING/BLOCK call so a human can still allow it."""
    _held[event.event_id] = Held(args=args, hard_block=hard_block, narrate=narrate)
    while len(_held) > MAX_HELD:
        _held.popitem(last=False)
    if event.decision == "PENDING":
        _timers[event.event_id] = asyncio.get_running_loop().create_task(_expire(event.event_id))


def expire_orphans() -> int:
    """At startup: calls still PENDING lost their arguments, timer and waiting agent with the last
    process, so they can never run. Block them (and log it). Returns how many."""
    count = 0
    for event in store.pending_events():
        updated = event.model_copy(update={
            "decision": "BLOCK", "approved_by": "restart", "override": False, "overridable": False,
            "reasons": event.reasons + ["The server restarted before anyone answered"]})
        count += store.update_event(updated, expected_decision="PENDING") is not None
    return count


async def wait(event_id: str) -> str:
    """For the agent: block until the human decides; returns the tool result text."""
    loop = asyncio.get_running_loop()
    event = store.get_event(event_id)
    if event is not None and event.decision != "PENDING":  # resolved before we started waiting
        return executor.blocked_text(event, narrate=False).text if event.decision == "BLOCK" else             f"{event.tool} -> {event.decision}"
    fut = _waiters.setdefault(event_id, loop.create_future())
    return await fut


async def _expire(event_id: str) -> None:
    await asyncio.sleep(settings.approval_timeout_seconds)
    try:
        await _finish(event_id, approve=False, by="timeout",
                      note=f"No human decision within {settings.approval_timeout_seconds} s")
    except ApprovalError:
        pass  # already resolved


async def resolve(event_id: str, body: ApprovalRequest) -> GuardEvent:
    event = store.get_event(event_id)
    if event is None:
        raise ApprovalError(404, "unknown event_id")
    held = _held.get(event_id)
    note = f"Human note: {secrets_pii.redact(body.reason)}" if body.reason else None

    if event.decision == "PENDING":
        if body.approve and held is None:
            raise ApprovalError(410, "request expired (server restarted); deny it instead")
        return await _finish(event_id, body.approve, "human", note)
    if event.decision == "BLOCK" and body.approve:
        if held is None:
            raise ApprovalError(410, "original call is no longer available (server restarted)")
        if held.hard_block:
            raise ApprovalError(403, f"hard block cannot be overridden: {held.hard_block}")
        return await _finish(event_id, True, "human", note)
    raise ApprovalError(409, f"event is already {event.decision}")


async def _finish(event_id: str, approve: bool, by: str, note: str | None) -> GuardEvent:
    event = store.get_event(event_id)
    if event is None or event.decision not in ("PENDING", "BLOCK"):
        raise ApprovalError(409, "event was already resolved")
    was = event.decision
    reasons = event.reasons + [r for r in (note, "Overridden by a human" if approve and was == "BLOCK"
                                           else None) if r]
    updated = event.model_copy(update={
        "decision": "ALLOW" if approve else "BLOCK",
        "approved_by": by, "override": approve, "reasons": reasons, "overridable": False})
    stored = store.update_event(updated, expected_decision=was)
    if stored is None:
        raise ApprovalError(409, "event was already resolved")

    timer = _timers.pop(event_id, None)
    if timer and timer is not asyncio.current_task():
        timer.cancel()
    held = _held.pop(event_id, None)
    narrate = held.narrate if held else True
    if approve and held:
        outcome = await asyncio.to_thread(executor.run_tool, stored, held.args, narrate)
    else:
        outcome = executor.blocked_text(stored, narrate)
    await executor.report(stored, "approval_resolved", outcome)
    fut = _waiters.pop(event_id, None)
    if fut and not fut.done():
        fut.set_result(outcome.text)
    return stored
