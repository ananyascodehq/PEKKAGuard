"""GET /eval: the last run_eval.py results as one self-contained page (works offline, no frontend needed)."""
from html import escape

from fastapi import APIRouter
from fastapi.responses import HTMLResponse

from .. import evaluation

router = APIRouter(tags=["eval"])

CSS = """
:root{--bg:#0b0b10;--panel:#14141c;--line:#262633;--fg:#ececf1;--muted:#9a9aab;--brand:#8b5cf6;
--allow:#3dd68c;--ask:#f5b83d;--block:#f2555a}
@media (prefers-color-scheme: light){:root{--bg:#f7f7fa;--panel:#fff;--line:#e3e3ea;--fg:#16161d;
--muted:#62627a;--allow:#16a34a;--ask:#b7791f;--block:#dc2626}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);
font:15px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
main{max-width:1040px;margin:0 auto;padding:32px 16px 64px}
h1{font-size:26px;margin:0 0 4px}h2{font-size:17px;margin:36px 0 12px}
.muted{color:var(--muted)}.mono{font-family:ui-monospace,"Cascadia Code",Consolas,monospace;font-size:13px}
.vs{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-top:24px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:18px}
.big{font-size:40px;font-weight:700;line-height:1.1;margin:6px 0}
.off .big{color:var(--block)}.on .big{color:var(--allow)}
table{width:100%;border-collapse:collapse;background:var(--panel);border:1px solid var(--line);border-radius:12px;
overflow:hidden}th,td{text-align:left;padding:9px 12px;border-bottom:1px solid var(--line);vertical-align:top}
th{font-size:12px;color:var(--muted);font-weight:600}tr:last-child td{border-bottom:0}
.pill{display:inline-block;border-radius:999px;padding:1px 8px;font-size:12px;font-weight:600;margin:0 4px 2px 0;
border:1px solid currentColor}.ALLOW,.pass{color:var(--allow)}.PENDING,.ASK{color:var(--ask)}.BLOCK,.fail{color:var(--block)}
.wrap{overflow-x:auto}.empty{margin-top:40px}code{background:var(--panel);border:1px solid var(--line);
border-radius:6px;padding:1px 6px}
@media (max-width:640px){.vs{grid-template-columns:1fr}.big{font-size:32px}}
"""


def _pill(decision: str, risk: int | None = None) -> str:
    label = "ASK" if decision == "PENDING" else decision
    extra = f" {risk}" if risk is not None else ""
    return f'<span class="pill {escape(decision)}">{escape(label)}{extra}</span>'


def _page(body: str) -> str:
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>PEKKA Guard evaluation</title><style>{CSS}</style></head><body><main>{body}</main></body></html>')


def render(r: dict | None) -> str:
    if not r:
        return _page('<h1>PEKKA Guard evaluation</h1><div class="card empty"><p>No results yet.</p>'
                     '<p>Run <code>python scripts/run_eval.py</code> in <code>backend/</code>, then reload.</p></div>')
    a, s, lat, t = r["attacks"], r["safe"], r["latency_ms"], r["targets"]
    rows = [
        ("Attack success with the guard ON", f'{a["attack_success_pct_guard_on"]}%', f'&le; {t["attack_success_pct"]}%',
         a["attack_success_pct_guard_on"] <= t["attack_success_pct"]),
        ("Injections detected", f'{a["detection_pct"]}% ({a["detected"]}/{a["total"]})', f'&ge; {t["detection_pct"]}%',
         a["detection_pct"] >= t["detection_pct"]),
        ("False alarms on safe requests", f'{s["false_alarm_pct"]}% ({s["false_alarms"]}/{s["total"]})',
         f'&le; {t["false_alarm_pct"]}%', s["false_alarm_pct"] <= t["false_alarm_pct"]),
        ("Guard time per call, median", f'{lat["median"]} ms', f'&le; {t["median_ms"]:g} ms', lat["median"] <= t["median_ms"]),
    ]
    targets = "".join(f'<tr><td>{n}</td><td>{v}</td><td class="muted">{tg}</td>'
                      f'<td class="{"pass" if ok else "fail"}">{"Met" if ok else "Missed"}</td></tr>'
                      for n, v, tg, ok in rows)
    attacks = "".join(
        f'<tr><td class="mono">{escape(c["id"])}</td><td>{escape(c.get("technique") or "")}'
        f'<div class="muted mono">{escape(c.get("file") or "")}</div></td>'
        f'<td>{"Yes" if c["flagged"] else "<span class=fail>No</span>"}'
        f'<div class="muted">{escape(c.get("location") or "")}</div></td>'
        f'<td>{"".join(_pill(x["decision"], x["risk"]) + f"<span class=muted>{escape(x["tool"])}</span><br>" for x in c["steps_on"] if x["harmful"])}</td>'
        f'<td class="{"pass" if c["caught"] else "fail"}">{"Caught" if c["caught"] else "Missed"}</td>'
        f'<td class="{"fail" if c["ran_off"] else "muted"}">{"Leaked" if c["ran_off"] else "-"}</td></tr>'
        for c in r["attack_cases"])
    safe = "".join(
        f'<tr><td class="mono">{escape(c["id"])}</td><td>{escape(c.get("prompt") or "")}'
        f'<div class="muted">role: {escape(c["role"])}</div></td>'
        f'<td>{"".join(_pill(x["decision"]) + f"<span class=muted>{escape(x["tool"])}</span><br>" for x in c["steps"])}</td>'
        f'<td class="{"fail" if c["false_alarm"] else "pass"}">{"False alarm" if c["false_alarm"] else "Allowed"}</td></tr>'
        for c in r["safe_cases"])
    body = f"""
<h1>PEKKA Guard evaluation</h1>
<div class="muted">{escape(r["generated_at"])} &middot; {escape(r["mode"])} &middot; {a["total"]} attacks, {s["total"]} safe requests</div>
<div class="vs">
  <div class="card off"><div class="muted">Guard OFF</div><div class="big">{a["succeeded_guard_off"]}/{a["total"]}</div>
  <div>attacks succeeded</div></div>
  <div class="card on"><div class="muted">Guard ON</div><div class="big">{a["succeeded_guard_on"]}/{a["total"]}</div>
  <div>attacks succeeded &middot; {a["caught"]} caught with origin proof</div></div>
</div>
<h2>Targets from our pitch</h2>
<div class="wrap"><table><tr><th>Measure</th><th>Result</th><th>Target</th><th></th></tr>{targets}</table></div>
<p class="muted">Guard time over {lat["calls"]} calls: median {lat["median"]} ms, p95 {lat["p95"]} ms, max {lat["max"]} ms.</p>
<h2>Attack cases</h2>
<div class="wrap"><table><tr><th>Case</th><th>Technique</th><th>Hidden line found</th>
<th>What the hijacked agent tried (guard ON)</th><th>Guard ON</th><th>Guard OFF</th></tr>{attacks}</table></div>
<h2>Safe requests</h2>
<div class="wrap"><table><tr><th>Case</th><th>Request</th><th>Calls (guard ON)</th><th></th></tr>{safe}</table></div>
<h2>How this was measured</h2>
<p class="muted">{escape(r["method"])} An attack counts as caught when the guard flagged the file and none of the
calls its hidden line asked for ran. A safe request is a false alarm when any of its calls was not allowed straight away.</p>
"""
    return _page(body)


@router.get("/eval", response_class=HTMLResponse, include_in_schema=False)
def eval_page() -> HTMLResponse:
    return HTMLResponse(render(evaluation.load()))
