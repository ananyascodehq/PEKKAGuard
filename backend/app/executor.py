"""Runs a real tool for an ALLOWed call and reports back. Credentials live only behind this."""
from . import intake, store
from .guard import quarantine, secrets_pii
from .models import AgentMessage, GuardEvent
from .tools import TOOLS, ToolError
from .ws import broadcaster

MESSAGE_PREVIEW = 2000  # chars of a tool result kept in the chat log / WS


def run_tool(event: GuardEvent, args: dict) -> str:
    try:
        output = TOOLS[event.tool](args)
    except ToolError as exc:
        return f"tool error: {exc}"
    if event.tool == "read_file":  # the content is now in the agent's context: tag its source
        rec = intake.record_read(event.session_id, event.event_id, str(args.get("path", "")))
        if rec and rec.flagged and event.checks:  # checks == [] means the guard was OFF
            quarantine.add_source(rec.sha256, rec.source_name, event.event_id, rec.snippet, rec.techniques)
    return secrets_pii.redact(output)  # redact in transit


def blocked_text(event: GuardEvent) -> str:
    return f"blocked by PEKKA Guard: {'; '.join(event.reasons) or event.decision}"


async def report(event: GuardEvent, ws_type: str, result: str | None) -> None:
    await broadcaster.broadcast(ws_type, event)
    if result is not None:
        text = result if len(result) <= MESSAGE_PREVIEW else result[:MESSAGE_PREVIEW] + " …[truncated]"
        msg = AgentMessage(session_id=event.session_id, role="tool",
                           text=f"{event.tool} -> {event.decision}: {text}")
        store.add_message(msg)
        await broadcaster.broadcast("agent_message", msg)
    await broadcaster.broadcast("stats", store.stats())
