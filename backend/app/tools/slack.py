"""post_slack: a message to the team's Slack channel. Kept in sandbox/outbox/; really posted
only when real delivery is configured (delivery.py)."""
import json
import uuid
from datetime import datetime, timezone

from ..config import settings
from . import delivery
from .email import attachments
from .errors import ToolError
from .files import read_file


def post_slack(args: dict) -> str:
    text = str(args.get("text", "")).strip()
    files = {a: read_file({"path": a}) for a in attachments(args)}
    if not (text or files):
        raise ToolError("nothing to post")
    message = {"text": text, "attachments": files, "sent_at": datetime.now(timezone.utc).isoformat()}
    outbox = settings.sandbox_dir / "outbox"
    outbox.mkdir(parents=True, exist_ok=True)
    name = f"slack_{uuid.uuid4().hex[:8]}.json"
    (outbox / name).write_text(json.dumps(message, indent=2), encoding="utf-8")
    full = "\n\n".join([text, *(f"{path}:\n{content}" for path, content in files.items())]).strip()
    note = delivery.slack(full)
    return f"message posted to Slack (outbox/{name})" + (f". {note}" if note else "")
