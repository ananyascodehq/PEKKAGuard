"""send_email: nothing leaves the laptop; mail is written to sandbox/outbox/."""
import json
import uuid
from datetime import datetime, timezone

from ..config import settings
from .errors import ToolError
from .files import read_file


def recipients(args: dict) -> list[str]:
    """All addresses from to/cc/bcc (string with , or ; or a list)."""
    out: list[str] = []
    for key in ("to", "cc", "bcc"):
        value = args.get(key) or []
        if isinstance(value, str):
            value = value.replace(";", ",").split(",")
        out += [str(v).strip() for v in value if str(v).strip()]
    return out


def attachments(args: dict) -> list[str]:
    value = args.get("attachments") or args.get("attachment") or []
    return [value] if isinstance(value, str) else [str(v) for v in value]


def send_email(args: dict) -> str:
    to = recipients(args)
    if not to:
        raise ToolError("no recipient")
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
    return f"email sent to {', '.join(to)} (outbox/{name})"
