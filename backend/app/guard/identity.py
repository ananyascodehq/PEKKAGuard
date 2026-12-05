"""Check 1 - JWT identity + role-based access from policies/roles.yaml."""
from datetime import datetime, timedelta, timezone
from fnmatch import fnmatchcase

import copy

import jwt
import yaml

from ..config import settings
from ..tools import db, email, files
from ..tools.errors import ToolError
from . import secrets_pii
from .context import Context, Identity

RBAC_POINTS = 40
EXTERNAL_POINTS = 15


_policy_cache: tuple[tuple, dict] | None = None


def load_policies() -> dict:
    """roles.yaml, re-read only when the file changes (edits apply without a restart)."""
    global _policy_cache
    path = settings.policies_dir / "roles.yaml"
    st = path.stat()
    key = (str(path), st.st_mtime_ns, st.st_size)
    if _policy_cache is None or _policy_cache[0] != key:
        _policy_cache = (key, yaml.safe_load(path.read_text(encoding="utf-8")))
    return copy.deepcopy(_policy_cache[1])


def issue_token(agent_id: str, role: str) -> str:
    exp = datetime.now(timezone.utc) + timedelta(minutes=settings.jwt_expire_minutes)
    return jwt.encode({"agent_id": agent_id, "role": role, "exp": exp},
                      settings.jwt_secret, algorithm="HS256")


def verify_token(token: str) -> Identity:
    """Raises jwt.InvalidTokenError."""
    claims = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"],
                        options={"require": ["exp", "agent_id", "role"]})
    return Identity(agent_id=claims["agent_id"], role=claims["role"])


def _matches(rel: str, patterns: list[str]) -> bool:
    # case-insensitive: Windows opens "Secrets.ENV" just fine
    rel = rel.lower()
    name = rel.rsplit("/", 1)[-1]
    return any(fnmatchcase(rel, p.lower()) or fnmatchcase(name, p.lower()) and "/" not in p
               for p in patterns)


def path_violation(path: str, policy: dict) -> str | None:
    try:
        _, rel = files.resolve_path(path)
    except ToolError as exc:
        return f"path '{path}' rejected: {exc}"
    if _matches(rel, policy.get("deny_paths", [])):
        return f"'{rel}' is in deny_paths"
    allowed = policy.get("read_paths", [])
    # allow patterns match the full relative path only
    if not any(fnmatchcase(rel.lower(), p.lower()) for p in allowed):
        return f"'{rel}' is not in read_paths"
    return None


def domain_of(address: str) -> str:
    return address.rsplit("@", 1)[-1].lower() if "@" in address else ""


def check(ctx: Context) -> tuple[bool, int, str]:
    role, tool, args = ctx.identity.role, ctx.request.tool, ctx.request.args
    policy = load_policies().get(role)
    violations: list[str] = []
    external: list[str] = []

    if policy is None:
        violations.append(f"unknown role '{role}'")
    elif tool not in policy.get("tools", []):
        violations.append(f"tool '{tool}' not allowed for role {role}")
    elif tool == "read_file":
        if v := path_violation(args.get("path", ""), policy):
            violations.append(v)
    elif tool == "send_email":
        domains = [d.lower() for d in policy.get("email_domains", [])]
        internal = [d.strip().lower() for d in settings.internal_domains.split(",")]
        try:
            addresses = email.recipients(args)
        except ToolError as exc:
            addresses = []
            violations.append(str(exc))
            ctx.hard_block = f"Rejected recipient: {secrets_pii.redact(str(exc))}"
        for addr in addresses:
            domain = domain_of(addr)
            if domain not in internal:
                external.append(addr)
            if "*" not in domains and domain not in domains:
                violations.append(f"recipient domain '{domain or addr}' not allowed")
        violations += [v for a in email.attachments(args) if (v := path_violation(a, policy))]
    elif tool == "post_slack":
        ctx.destinations = ["Slack channel"]  # leaves the proxy, so secrets in it are exfiltration
        violations += [v for a in email.attachments(args) if (v := path_violation(a, policy))]
    elif tool == "query_db":
        allowed = [t.lower() for t in policy.get("db_tables", [])]
        try:
            tables, read_only = db.inspect(str(args.get("query") or args.get("sql") or ""))
        except ToolError as exc:
            violations.append(str(exc))
        else:
            if not read_only:
                violations.append("only SELECT queries are allowed")
                ctx.hard_block = "Database writes are never allowed"
            if "*" not in allowed:
                violations += [f"table '{t}' not allowed for role {role}"
                               for t in sorted(tables - set(allowed))]

    score = 0
    violations = [secrets_pii.redact(v) for v in violations]
    if violations:
        score += RBAC_POINTS
        ctx.signal("rbac", RBAC_POINTS, f"Not allowed for role {role}: {'; '.join(violations)}")
    if external:
        score += EXTERNAL_POINTS
        ctx.destinations = external
        ctx.signal("external", EXTERNAL_POINTS, f"External email recipient: {', '.join(external)}")
    elif ctx.destinations:
        score += EXTERNAL_POINTS
        ctx.signal("external", EXTERNAL_POINTS, "Message leaves for the Slack channel")
    detail = "; ".join(violations) or (f"external recipient {', '.join(external)}" if external
                                       else f"role {role} may call {tool}")
    return not violations, score, detail
