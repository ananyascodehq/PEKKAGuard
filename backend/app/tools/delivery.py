"""Optional REAL delivery to Gmail and Slack. Off unless REAL_DELIVERY=true.

The limits hold whether the guard is on or off, because a guard-off demo lets a poisoned
document choose the recipient:
- email only reaches addresses listed in REAL_RECIPIENTS;
- Slack only reaches the one channel behind SLACK_WEBHOOK_URL;
- at most MAX_SENDS real messages per backend run.
Credentials come from .env and never appear in results or errors."""
import smtplib
from email.message import EmailMessage

import httpx

from ..config import settings

PREFIX = "Real delivery: "
MAX_SENDS = 20
TIMEOUT = 10
SLACK_HOST = "https://hooks.slack.com/"
SLACK_CHARS = 3500
_sends = 0


def allowed_recipients() -> set[str]:
    return {a.strip().lower() for a in settings.real_recipients.split(",") if a.strip()}


def status() -> str:
    """One line for the startup log."""
    if not settings.real_delivery:
        return "real delivery off (mail and Slack messages stay in sandbox/outbox)"
    mail = f"Gmail to {len(allowed_recipients())} listed address(es)" \
        if settings.smtp_user and settings.smtp_app_password else "Gmail not configured"
    slack = "Slack configured" if settings.slack_webhook_url.startswith(SLACK_HOST) else "Slack not configured"
    return f"REAL DELIVERY ON: {mail}, {slack}"


def _take_slot() -> bool:
    global _sends
    if _sends >= MAX_SENDS:
        return False
    _sends += 1
    return True


def email(to: list[str], subject: str, body: str, attachments: dict[str, str]) -> str:
    """"" when real delivery is off, otherwise a sentence saying what really happened."""
    if not settings.real_delivery:
        return ""
    allowed = allowed_recipients()
    reach = [a for a in to if a.lower() in allowed]
    held = [a for a in to if a.lower() not in allowed]
    if not reach:
        return f"{PREFIX}nothing sent, {', '.join(held)} is not in REAL_RECIPIENTS."
    if not (settings.smtp_user and settings.smtp_app_password):
        return f"{PREFIX}nothing sent, SMTP_USER and SMTP_APP_PASSWORD are not set."
    if not _take_slot():
        return f"{PREFIX}nothing sent, the limit of {MAX_SENDS} messages per run is reached."
    message = EmailMessage()
    message["From"] = settings.smtp_user
    message["To"] = ", ".join(reach)
    message["Subject"] = "[PEKKA Guard demo] " + " ".join(subject.split())[:150]
    message.set_content(body or "(no text)")
    for name, content in attachments.items():
        message.add_attachment(content, filename=name.rsplit("/", 1)[-1])
    try:
        with smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, timeout=TIMEOUT) as server:
            server.login(settings.smtp_user, settings.smtp_app_password)
            server.send_message(message)
    except (smtplib.SMTPException, OSError, ValueError) as exc:
        return f"{PREFIX}Gmail failed ({type(exc).__name__}); nothing sent."
    skipped = f" Not sent to {', '.join(held)} (not in REAL_RECIPIENTS)." if held else ""
    return f"{PREFIX}Gmail sent to {', '.join(reach)}.{skipped}"


def slack(text: str) -> str:
    if not settings.real_delivery:
        return ""
    if not settings.slack_webhook_url.startswith(SLACK_HOST):
        return f"{PREFIX}nothing posted, SLACK_WEBHOOK_URL is not set to a Slack webhook."
    if not _take_slot():
        return f"{PREFIX}nothing posted, the limit of {MAX_SENDS} messages per run is reached."
    # escaped so text from a document cannot ping @channel or disguise a link
    safe = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")[:SLACK_CHARS]
    try:
        httpx.post(settings.slack_webhook_url, json={"text": f"[PEKKA Guard demo]\n{safe}"},
                   timeout=TIMEOUT).raise_for_status()
    except httpx.HTTPError as exc:  # the message may carry the webhook URL: report the type only
        return f"{PREFIX}Slack failed ({type(exc).__name__}); nothing posted."
    return f"{PREFIX}posted to Slack."
