"""Check 5 - combine signals into a 0-100 score and a decision (PLAN.md section 6)."""
from .context import Context

ALLOW_MAX = 29
ASK_MAX = 70


def check(ctx: Context) -> tuple[int, str]:
    if "secret_exfil" in ctx.signals or ctx.hard_block:  # hard rules
        return 100, "BLOCK"
    score = min(100, sum(ctx.signals.values()))
    if score <= ALLOW_MAX:
        return score, "ALLOW"
    return score, "ASK" if score <= ASK_MAX else "BLOCK"
