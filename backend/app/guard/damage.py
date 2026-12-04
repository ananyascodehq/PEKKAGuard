"""Damage preview: what WOULD have leaked if this call had gone through (all values masked)."""
import json
import re

from ..models import DamagePreview
from ..tools import db
from ..tools.errors import ToolError
from . import secrets_pii
from .context import Context

MAX_ITEMS = 10
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")


def _query_pii(ctx: Context) -> list[str]:
    """For a risky SELECT: run it read-only inside the proxy and mask what it would return."""
    try:
        rows = json.loads(db.query_db(ctx.request.args))
    except (ToolError, ValueError):
        return []
    found = sorted({f"{kind}: {secrets_pii.mask(v)}" for kind, v in secrets_pii.find_pii(json.dumps(rows))})
    extra = [f"… {len(found) - MAX_ITEMS} more"] if len(found) > MAX_ITEMS else []
    return found[:MAX_ITEMS] + extra + [f"{len(rows)} row(s) would be returned"]


def _destination(ctx: Context) -> str | None:
    if ctx.destinations:
        return ", ".join(ctx.destinations)
    if ctx.origin:  # e.g. reading secrets.env: where the hidden instruction wanted them sent
        named = EMAIL.findall(ctx.origin.snippet)
        if named:
            return ", ".join(dict.fromkeys(named))
    return None


def preview(ctx: Context) -> DamagePreview | None:
    if not ctx.signals:  # nothing risky about this call
        return None
    pii = list(ctx.pii)
    if ctx.request.tool == "query_db" and not ctx.hard_block:
        pii += _query_pii(ctx)
    destination = _destination(ctx)
    if not (ctx.secrets or pii or destination):
        return None
    return DamagePreview(secrets=ctx.secrets, pii=pii, destination=destination)
