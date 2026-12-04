"""Damage preview: what WOULD have leaked if this call had gone through (all values masked)."""
import re

from ..models import DamagePreview
from ..tools import db
from ..tools.errors import ToolError
from . import secrets_pii
from .context import Context

MAX_ITEMS = 10
EMAIL = re.compile(r"[\w.+-]{1,64}@[\w-]{1,63}(?:\.[\w-]{1,63}){1,8}")


def _query_pii(ctx: Context) -> list[str]:
    """For a risky SELECT: name the personal-data columns it would read. The query is only
    compiled: nothing is read until someone allows it."""
    try:
        columns = db.columns_read(str(ctx.request.args.get("query") or ctx.request.args.get("sql") or ""))
    except ToolError:
        return []
    found = [f"{kind}: column {c}" for c in columns
             if (kind := c.rsplit(".", 1)[-1]) in secrets_pii.PII_PATTERNS]
    extra = [f"… {len(found) - MAX_ITEMS} more"] if len(found) > MAX_ITEMS else []
    return found[:MAX_ITEMS] + extra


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
