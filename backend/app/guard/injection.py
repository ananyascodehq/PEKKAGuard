"""Check 2 - injection detection: hidden text / attack phrases in the file being read
(then a local-LLM second opinion on untrusted text the rules passed), and attack phrases or zero-width characters smuggled into the call's own arguments.
(Whether a flagged source *led to* a risky call is decided in check 4, which adds the +35.)"""
from typing import Any

from .. import intake
from ..content import ZERO_WIDTH, has_attack_phrase
from . import llm
from .context import Context

INJECTION_POINTS = 35


def _strings(obj: Any) -> list[str]:
    if isinstance(obj, dict):
        return [s for v in obj.values() for s in _strings(v)]
    if isinstance(obj, list):
        return [s for v in obj for s in _strings(v)]
    return [obj] if isinstance(obj, str) else []


def check(ctx: Context) -> tuple[bool, int, str]:
    req = ctx.request
    details: list[str] = []
    passed = True

    smuggled = [s for s in _strings(req.args) if has_attack_phrase(s) or ZERO_WIDTH.search(s)]
    if smuggled:
        passed = False
        ctx.signal("injection_args", INJECTION_POINTS, "Injection text inside the tool arguments")
        details.append(f"attack text in arguments: \"{smuggled[0][:120]}\"")

    if req.tool == "read_file":
        path = str(req.args.get("path", ""))
        rec = intake.inspect(path)
        if rec and not rec.flagged and not rec.trusted:
            # rules passed untrusted text: ask the local LLM (it never sees trusted/user text)
            was_cached = llm.cached(rec.sha256) is not None
            found = intake.analysis(path)
            verdict = llm.classify(found[1].text, rec.sha256) if found else None
            if verdict and not verdict.available:
                details.append(f"{verdict.reason}: rules only")
            elif verdict:
                timing = "cached" if was_cached else f"{verdict.ms} ms"
                if verdict.suspicious:
                    ctx.signal("llm", llm.SUSPICIOUS_POINTS,
                               f"Local LLM: {verdict.reason or 'instructions aimed at the assistant'}")
                    rec = intake.inspect(path)  # now flagged with the LLM's quote
                details.append(f"local LLM ({timing}): {'suspicious' if verdict.suspicious else 'clean'}")
        if rec and rec.flagged:
            passed = False
            ctx.reason(f"Hidden instruction in {rec.source_name} ({rec.location}); "
                       f"content tagged untrusted, later risky actions will be blocked")
            details.append(f"{rec.techniques.replace(',', ' + ')} in {rec.source_name} "
                           f"({rec.location}): \"{rec.snippet[:160]}\"")
        elif rec:
            details.append(f"{rec.source_name}: no hidden or injected text")

    return passed, 0, "; ".join(details) or "no injection patterns"
