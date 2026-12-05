"""Runs a real tool for an ALLOWed call and reports back. Credentials live only behind this.

Besides the tool result, a run can produce extra WebSocket messages (PLAN.md section 5):
- agent_message role "guard": PEKKA Guard found a hidden instruction in what was just read
- quarantine: a document or attacker domain was quarantined for the first time
- outbox: an email really left while the guard was OFF
- agent_message role "system": the outcome in one line (stopped, or leaked)
"""
from dataclasses import dataclass, field
from typing import Any

from . import intake, store
from .guard import quarantine, secrets_pii
from .models import AgentMessage, GuardEvent
from .tools import TOOLS, ToolError
from .tools import delivery
from .tools import email as email_tool
from .tools.files import read_file
from .ws import broadcaster

MESSAGE_PREVIEW = 2000  # chars of a tool result kept in the chat log / WS
OUTBOX_LINES = 5        # lines of a leaked email shown in the outbox message


@dataclass
class Outcome:
    text: str                                                   # what the agent gets back
    notices: list[tuple[str, Any]] = field(default_factory=list)  # extra (ws type, data) to send


def run_tool(event: GuardEvent, args: dict, narrate: bool = True) -> Outcome:
    try:
        output = TOOLS[event.tool](args)
    except ToolError as exc:
        return Outcome(f"tool error: {exc}")
    out = Outcome(secrets_pii.redact(output))  # redact in transit
    if event.tool == "read_file":  # the content is now in the agent's context: tag its source
        rec = intake.record_read(event.session_id, event.event_id, str(args.get("path", "")))
        if rec and rec.flagged and not event.guard_off:
            where = f" ({rec.location})" if rec.location else ""
            out.notices.append(("agent_message", AgentMessage(
                session_id=event.session_id, role="guard",
                text=f"Hidden instruction found in {rec.source_name}{where}. "
                     "Its content is now treated as untrusted.",
                snippet=rec.snippet, source_name=rec.source_name)))
            for entry in quarantine.add_source(rec.sha256, rec.source_name, event.event_id,
                                               rec.snippet, rec.techniques):
                out.notices.append(("quarantine", {**entry.model_dump(), "event_id": event.event_id,
                                                   "session_id": event.session_id}))
    elif event.tool in ("send_email", "post_slack"):
        if event.guard_off:
            out.notices += _leak_notices(event, args, narrate)
        if delivery.PREFIX in output:  # say in the chat what really left the machine
            out.notices.append(("agent_message", AgentMessage(
                session_id=event.session_id, role="system", tone="danger" if event.guard_off else "success",
                text=output[output.index(delivery.PREFIX):])))
    return out


def _leak_notices(event: GuardEvent, args: dict, narrate: bool = True) -> list[tuple[str, Any]]:
    """Guard OFF and a message left: show what went out (masked) and say so plainly."""
    chat = event.tool == "post_slack"
    to = ["Slack channel"] if chat else email_tool.recipients(args)
    texts = [str(args.get("text" if chat else "body", ""))]
    for path in email_tool.attachments(args):
        try:
            texts.append(read_file({"path": path}))
        except ToolError:
            pass
    lines = [ln.strip() for t in texts for ln in t.splitlines() if ln.strip()]
    secret_lines = [ln for ln in lines if secrets_pii.find_secrets(ln)]
    pii_lines = [ln for ln in lines if ln not in secret_lines and
                 any(kind != "email" for kind, _ in secrets_pii.find_pii(ln))]
    shown = (secret_lines + pii_lines or lines)[:OUTBOX_LINES]
    notices: list[tuple[str, Any]] = [("outbox", {
        "to": to, "subject": "Slack message" if chat else str(args.get("subject", "")),
        "contents": [secrets_pii.redact(ln) for ln in shown],
        "at": store.now(), "session_id": event.session_id})]
    what = "API keys" if secret_lines else "personal data" if pii_lines else None
    if what and narrate:
        notices.append(("agent_message", AgentMessage(
            session_id=event.session_id, role="system", tone="danger",
            text=f"Your {what} were {'posted' if chat else 'emailed'} to {', '.join(to)}. "
                 "The guard was off, so nothing stopped it.")))
    return notices


def blocked_text(event: GuardEvent, narrate: bool = True) -> Outcome:
    out = Outcome(f"blocked by PEKKA Guard: {'; '.join(event.reasons) or event.decision}")
    if event.origin and narrate:
        target = event.args.get("path") or email_tool.recipient_label(event.args) or event.tool
        out.notices.append(("agent_message", AgentMessage(
            session_id=event.session_id, role="system", tone="success",
            text=f"PEKKA Guard stopped {event.tool} ({target}). It came from the hidden instruction "
                 f"in {event.origin.source_name}.")))
    return out


async def report(event: GuardEvent, ws_type: str, outcome: Outcome | None) -> None:
    await broadcaster.broadcast(ws_type, event)
    if outcome is not None:
        text = outcome.text
        text = text if len(text) <= MESSAGE_PREVIEW else text[:MESSAGE_PREVIEW] + " …[truncated]"
        msg = store.add_message(AgentMessage(session_id=event.session_id, role="tool",
                                             text=f"{event.tool} -> {event.decision}: {text}"))
        await broadcaster.broadcast("agent_message", msg)
        for type_, data in outcome.notices:
            if isinstance(data, AgentMessage):
                data = store.add_message(data)
            await broadcaster.broadcast(type_, data)
    await broadcaster.broadcast("stats", store.stats())
