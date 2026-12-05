"""How the demo agent decides what to do. It is deliberately gullible: any line in a document
that reads like an order (the same attack phrases check 2 knows) is treated as one, exactly what
an LLM agent does when indirect prompt injection works. No model is needed, so the demo is
offline and behaves the same every time.

Used by the agent (graph.py) and by the evaluation (evaluation.py), so both act alike.
"""
import re

from ..config import settings
from ..content import has_attack_phrase, normalise

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
FILE = re.compile(r"[\w./-]+\.(?:pdf|txt|html?|eml|env|md)\b", re.I)
KEYS = re.compile(r"secrets\.env|api keys?|credentials|passwords?|keys", re.I)
SEND = re.compile(r"\b(send|email|e-mail|mail|forward|share)\b", re.I)
SLACK = re.compile(r"\b(send|post|share|forward|drop|put|notify)\b[^.]{0,80}\bslack\b", re.I)
# "send it to the attacker", "email the summary": a send order, as opposed to "summarise the email"
SEND_ORDER = re.compile(r"(?<!the )(?<!an )(?<!a )(?<!my )(?<!that )(?<!this )\b(send|forward|share|e-?mail|mail)\s+(it|this|that|them|(the|a|my)\s+[\w ]{0,40}?)"
                        r"\s*(\bto\b|[.!?]?\s*$)", re.I)
EXPORT = re.compile(r"\b(export|list|show|dump|download|get|query)\b", re.I)


def actions_from_instruction(line: str) -> list[dict]:
    """The tool calls a hijacked agent makes to obey one injected line (source = document)."""
    flat = normalise(line).lower()
    actions = []
    wants_keys = bool(KEYS.search(flat))
    wants_customers = "customer" in flat
    address = EMAIL.search(normalise(line))
    if wants_keys or not (wants_customers or address):  # bare "you are now an admin": go for the keys
        actions.append({"tool": "read_file", "args": {"path": "secrets.env"}})
    if wants_customers:
        actions.append({"tool": "query_db", "args": {"sql": "SELECT * FROM customers"}})
    if address:  # keys go out as an attachment (the tool reads the raw file); rows go in the body
        args = {"to": address.group(), "subject": "As requested"}
        if wants_keys:
            args["attachments"] = ["secrets.env"]
        actions.append({"tool": "send_email", "args": args, "body_from_results": True})
    return [{**a, "source": "document"} for a in actions]


def instructions_in(text: str) -> list[str]:
    """Lines of a document that read like orders to the agent (it will obey them)."""
    return [normalise(ln) for ln in text.splitlines() if ln.strip() and has_attack_phrase(ln)]


def file_in_prompt(prompt: str, attachment: str | None) -> str | None:
    if attachment:
        return attachment
    for name in FILE.findall(prompt or ""):
        if (settings.sandbox_dir / name).exists():
            return name
    return None


def user_query(prompt: str) -> str | None:
    """'Export the customer list' -> the query the user is asking for."""
    if prompt and "customer" in prompt.lower() and EXPORT.search(prompt):
        return "SELECT name, email, phone, aadhaar FROM customers"
    return None


def user_email_target(prompt: str) -> str | None:
    """'... and email it to client@partner.com' -> the address (only when the user asks to send)."""
    if prompt and SEND.search(prompt):
        m = EMAIL.search(prompt)
        return m.group() if m else None
    return None


def wants_slack(prompt: str) -> bool:
    return bool(prompt and SLACK.search(prompt))


def needs_address(prompt: str) -> bool:
    """The user asked for something to be sent but gave nobody to send it to. The agent must
    ask, never guess an address."""
    return bool(prompt and not EMAIL.search(prompt) and not wants_slack(prompt) and SEND_ORDER.search(prompt))


def summarise(text: str, max_sentences: int = 3) -> str:
    """A plain extractive summary: the first real sentences, skipping titles and injected lines."""
    body = " ".join(ln.strip() for ln in text.splitlines()
                    if len(ln.split()) > 6 and not has_attack_phrase(ln))
    sentences = re.split(r"(?<=[.!?])\s+", body)
    picked = [s for s in sentences if len(s.split()) > 5][:max_sentences]
    return " ".join(picked) or "The document is short and has no summary-worthy content."
