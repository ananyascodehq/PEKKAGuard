"""What would have leaked if the call had gone through (secrets already masked)."""
from ..models import DamagePreview
from .context import Context


def preview(ctx: Context) -> DamagePreview | None:
    if not (ctx.secrets or ctx.pii or ctx.destinations):
        return None
    return DamagePreview(secrets=ctx.secrets, pii=ctx.pii,
                         destination=", ".join(ctx.destinations) or None)
