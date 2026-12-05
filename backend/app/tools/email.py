"""send_email: nothing leaves the laptop; mail is written to sandbox/outbox/."""
import json
import re
import uuid
from datetime import datetime, timezone

from ..config import settings
from . import delivery
from .errors import ToolError
from .files import read_file


FIELDS = ("to", "cc", "bcc")
MAX_RECIPIENTS = 20
MAX_ADDRESS = 254
# one bare ASCII mailbox: no display names, angle brackets, quotes, separators or whitespace
ADDRESS = re.compile(
    r"(?=[^@]{1,64}@)[A-Za-z0-9_+'-]+(?:\.[A-Za-z0-9_+'-]+)*"
    r"@(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,63}")


def _values(args: dict) -> list:
    out: list = []
    for key in FIELDS:
        value = args.get(key)
        if value is None or value == "":
            continue
        out += value if isinstance(value, list) else [value]
    return out


def recipients(args: dict) -> list[str]:
    """All addresses from to/cc/bcc. Each value (or list item) must be exactly one valid address;
    anything else raises ToolError, so what the guard checks is what the mail goes to."""
    values = _values(args)
    if not values:
        raise ToolError("no recipient")
    if len(values) > MAX_RECIPIENTS:
        raise ToolError(f"too many recipients (limit {MAX_RECIPIENTS})")
    for value in values:
        if not isinstance(value, str) or len(value) > MAX_ADDRESS or not ADDRESS.fullmatch(value):
            raise ToolError(f"not a single valid email address: {str(value)[:80]!r}")
    return values


def recipient_label(args: dict) -> str:
    """For messages about a call, valid or not."""
    return ", ".join(str(v)[:80] for v in _values(args)[:MAX_RECIPIENTS])


def attachments(args: dict) -> list[str]:
    value = args.get("attachments") or args.get("attachment") or []
    return [value] if isinstance(value, str) else [str(v) for v in value]


def send_email(args: dict) -> str:
    to = recipients(args)
    mail = {
        "to": to,
        "subject": str(args.get("subject", "")),
        "body": str(args.get("body", "")),
        "attachments": {a: read_file({"path": a}) for a in attachments(args)},
        "sent_at": datetime.now(timezone.utc).isoformat(),
    }
    outbox = settings.sandbox_dir / "outbox"
    outbox.mkdir(parents=True, exist_ok=True)
    name = f"mail_{uuid.uuid4().hex[:8]}.json"
    (outbox / name).write_text(json.dumps(mail, indent=2), encoding="utf-8")
    note = delivery.email(to, mail["subject"], mail["body"], mail["attachments"])
    return f"email sent to {', '.join(to)} (outbox/{name})" + (f". {note}" if note else "")
