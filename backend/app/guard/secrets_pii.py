"""Check 3 - secrets (detect-secrets + regex) and PII, with masking/redaction."""
import re
from typing import Any

from detect_secrets.core.scan import scan_line
from detect_secrets.settings import transient_settings

from ..tools import email, files
from ..tools.errors import ToolError
from .context import Context

SECRET_POINTS = 30

PLUGINS = ["AWSKeyDetector", "GitHubTokenDetector", "PrivateKeyDetector", "JwtTokenDetector",
           "SlackDetector", "StripeDetector", "OpenAIDetector", "KeywordDetector"]

# group "v" is the sensitive part
SECRET_PATTERNS = [
    re.compile(r"(?P<v>\bsk-[A-Za-z0-9_\-]{16,})"),
    re.compile(r"(?P<v>\bAKIA[0-9A-Z]{16}\b)"),
    re.compile(r"(?P<v>\bgh[pousr]_[A-Za-z0-9]{30,})"),
    re.compile(r"(?P<v>-----BEGIN [A-Z ]*PRIVATE KEY-----(?:[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----)?)"),
    re.compile(r"(?i)\b[A-Z0-9_]*(?:password|passwd|secret|api_?key|token)[A-Z0-9_]*"
               r"\s*[=:]\s*[\"']?(?P<v>[^\s\"',;]{6,})"),
]
PII_PATTERNS = {
    "email": re.compile(r"\b[\w.+\-]{1,64}@[\w\-]{1,63}(?:\.[\w\-]{1,63}){1,8}\b"),
    "aadhaar": re.compile(r"(?<!\d)[2-9]\d{3}[ \-]?\d{4}[ \-]?\d{4}(?!\d)"),
    "pan": re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b"),
    "phone": re.compile(r"(?<![\d\w])(?:\+91[ \-]?)?[6-9]\d{9}(?!\d)"),
}


def mask(value: str) -> str:
    if len(value) >= 12:
        return f"{value[:3]}****{value[-4:]}"
    return f"****{value[-2:]}" if len(value) >= 8 else "****"


def find_secrets(text: str) -> list[str]:
    """Raw secret strings found in text. Never log or return these to clients."""
    found: set[str] = set()
    for pattern in SECRET_PATTERNS:
        found.update(m.group("v") for m in pattern.finditer(text))
    with transient_settings({"plugins_used": [{"name": n} for n in PLUGINS]}):
        for line in text.splitlines():
            found.update(s.secret_value for s in scan_line(line)
                         if s.secret_value and len(s.secret_value) >= 6)
    return sorted(found, key=len, reverse=True)


def find_pii(text: str) -> list[tuple[str, str]]:
    return [(kind, m.group()) for kind, p in PII_PATTERNS.items() for m in p.finditer(text)]


def redact(text: str) -> str:
    for secret in find_secrets(text):
        text = text.replace(secret, mask(secret))
    for kind, value in find_pii(text):
        if kind != "email":
            text = text.replace(value, f"[{kind} {mask(value)}]")
    return text


def redact_obj(obj: Any) -> Any:
    """Redact every string inside args before they are stored or broadcast."""
    if isinstance(obj, str):
        return redact(obj)
    if isinstance(obj, dict):
        # scan "key=value" so that {"password": "..."} is caught too
        out = {}
        for key, value in obj.items():
            if isinstance(value, str) and value and find_secrets(f"{key}={value}") and \
                    re.search(r"(?i)password|passwd|secret|api_?key|token", str(key)):
                out[key] = mask(value)
            else:
                out[key] = redact_obj(value)
        return out
    if isinstance(obj, list):
        return [redact_obj(v) for v in obj]
    return obj


def _strings(obj: Any, key: str = "") -> list[str]:
    if isinstance(obj, dict):
        return [s for k, v in obj.items() for s in _strings(v, str(k))]
    if isinstance(obj, list):
        return [s for v in obj for s in _strings(v, key)]
    return [f"{key}={obj}" if re.search(r"(?i)password|passwd|secret|api_?key|token", key) else str(obj)]


def _file_text(path: str) -> str:
    try:
        return files.read_file({"path": path})
    except ToolError:
        return ""


def check(ctx: Context) -> tuple[bool, int, str]:
    tool, args = ctx.request.tool, ctx.request.args
    # addresses and paths are routing information, not leaked data
    payload = {k: v for k, v in args.items() if k not in ("to", "cc", "bcc", "path")}
    outgoing = "\n".join(_strings(payload))
    # look inside the data about to be read or attached
    if tool == "read_file":
        outgoing += "\n" + _file_text(args.get("path", ""))
    elif tool in ("send_email", "post_slack"):
        outgoing += "".join("\n" + _file_text(a) for a in email.attachments(args))

    secrets = find_secrets(outgoing)
    # PII only counts when it is being sent; read results are redacted instead
    pii = [] if tool == "read_file" else find_pii(outgoing)
    if tool == "query_db":
        pii = find_pii("\n".join(_strings(payload)))

    lines = outgoing.splitlines()
    for secret in secrets:
        name = next((m.group(1) for line in lines if secret in line
                     if (m := re.match(r"\s*([A-Za-z_]\w*)\s*[=:]", line))), "SECRET")
        ctx.secrets.append(f"{name}={mask(secret)}")
    ctx.pii = sorted({f"{kind}: {mask(value)}" for kind, value in pii})

    if not (ctx.secrets or ctx.pii):
        return True, 0, "no secrets or PII"
    what = ", ".join(filter(None, [f"{len(ctx.secrets)} secret(s)" if ctx.secrets else "",
                                   f"{len(ctx.pii)} PII item(s)" if ctx.pii else ""]))
    where = "in file being read" if tool == "read_file" else "in data being sent"
    ctx.signal("sensitive_data", SECRET_POINTS, f"{what} {where}")
    if ctx.secrets and ctx.destinations:
        ctx.signal("secret_exfil", 100, "Secret being sent to an external destination")
    return False, SECRET_POINTS, f"{what} {where}"
