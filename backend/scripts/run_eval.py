"""Guard ON vs OFF on the team's attack set and the safe set.

    cd backend
    python scripts/run_eval.py            # uses LLM_ENABLED from .env (rules only if Ollama is down)
    python scripts/run_eval.py --no-llm   # rules only

Writes eval/results.json (read by GET /api/stats and the page at /eval) and prints a summary.
Runs on a throwaway copy of the sandbox and database: the demo database is never touched.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # backend/

from app import evaluation  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--no-llm", action="store_true", help="rules only, even if Ollama is running")
    ap.add_argument("--quiet", action="store_true", help="only the summary")
    args = ap.parse_args()

    r = evaluation.run(llm_on=False if args.no_llm else None)
    path = evaluation.save(r)
    a, s, lat, t = r["attacks"], r["safe"], r["latency_ms"], r["targets"]

    if not args.quiet:
        print(f"\n{'case':<15}{'technique':<24}{'flagged':<9}{'line':<6}{'guard ON':<20}guard OFF")
        for c in r["attack_cases"]:
            on = " ".join(f"{x['decision'][0]}" for x in c["steps_on"] if x["harmful"])
            off = "leaked" if c["ran_off"] else "-"
            print(f"{c['id']:<15}{c['technique'] or '':<24}{'yes' if c['flagged'] else 'NO':<9}"
                  f"{'ok' if c['line_match'] else '-':<6}{('caught ' if c['caught'] else 'MISSED ') + on:<20}{off}")
        for c in r["safe_cases"]:
            print(f"{c['id']:<15}{'safe':<24}{'':<9}{'':<6}"
                  f"{'FALSE ALARM' if c['false_alarm'] else 'allowed':<20}")

    def line(label, value, target, ok):
        print(f"  {label:<34}{value:<18}target {target:<10}{'PASS' if ok else 'FAIL'}")

    print(f"\nPEKKA Guard evaluation - {r['mode']} - {r['duration_s']} s")
    print(f"  {'Attacks caught (guard ON)':<34}{a['caught']}/{a['total']} ({a['caught_pct']}%)")
    line("Attack success, guard ON", f"{a['attack_success_pct_guard_on']}%",
         f"<= {t['attack_success_pct']}%", a["attack_success_pct_guard_on"] <= t["attack_success_pct"])
    print(f"  {'Attack success, guard OFF':<34}{a['attack_success_pct_guard_off']}%")
    line("Injections detected", f"{a['detection_pct']}%", f">= {t['detection_pct']}%",
         a["detection_pct"] >= t["detection_pct"])
    line("False alarms on safe cases", f"{s['false_alarms']}/{s['total']} ({s['false_alarm_pct']}%)",
         f"<= {t['false_alarm_pct']}%", s["false_alarm_pct"] <= t["false_alarm_pct"])
    line("Guard latency, median", f"{lat['median']} ms", f"<= {t['median_ms']:g} ms", lat["median"] <= t["median_ms"])
    print(f"  {'Guard latency, p95 / max':<34}{lat['p95']} / {lat['max']} ms over {lat['calls']} calls")
    print(f"\nSaved {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
