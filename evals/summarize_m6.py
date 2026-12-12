"""Summarize evals/results/m6.csv (the agent tasks) for docs/eval_report.md (Milestone 6, Part E).

    python evals/summarize_m6.py
    python evals/summarize_m6.py --file evals/results/m6_after.csv   # a rerun after a fix

It counts; it never grades. Task success is reported two ways:
  * auto_check: the runner's code checks (status, must_cite, must_decline, order lines);
  * your grade column, once you fill it in (pass or fail, with a grade_reason on every row).
Consistency is the share of tasks whose repeats ended with the same status and the same cited
part numbers. For the golden questions use evals/summarize_m5.py --file evals/results/m6_golden.csv.
"""

import argparse
import csv
import statistics
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_IN = ROOT / "evals" / "results" / "m6.csv"


def number(text):
    try:
        return float(text)
    except (TypeError, ValueError):
        return None


def pct(part, whole):
    return f"{100 * part / whole:.1f}%" if whole else "n/a"


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--file", default=str(DEFAULT_IN))
    args = parser.parse_args()

    with open(args.file, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        print("[FAIL] no rows")
        return 1

    auto_pass = sum(r["auto_check"] == "pass" for r in rows)
    graded = [r for r in rows if r["grade"].strip()]
    grade_pass = sum(r["grade"].strip().lower() == "pass" for r in graded)
    no_reason = [f"{r['task_id']}#{r['repeat']}" for r in graded if not r["grade_reason"].strip()]

    by_task = defaultdict(list)
    for r in rows:
        by_task[r["task_id"]].append(r)
    repeated = {t: rs for t, rs in by_task.items() if len(rs) > 1}
    consistent = sum(all(r["consistent_with_repeat_1"] == "True" for r in rs[1:])
                     for rs in repeated.values())

    costs = [c for c in (number(r["cost_usd"]) for r in rows) if c is not None]
    times = [t for t in (number(r["seconds"]) for r in rows) if t is not None]
    tin = [t for t in (number(r["tokens_in"]) for r in rows) if t is not None]
    tout = [t for t in (number(r["tokens_out"]) for r in rows) if t is not None]
    calls = [c for c in (number(r["model_calls"]) for r in rows) if c is not None]

    print(f"File: {args.file}")
    print(f"Runs: {len(rows)} ({len(by_task)} tasks)")
    print("Status per run: " + ", ".join(
        f"{s} {n}" for s, n in sorted(
            {s: sum(r['status'] == s for r in rows) for s in {r['status'] for r in rows}}.items())))
    print(f"\nTask success, auto_check: {auto_pass} of {len(rows)} runs = {pct(auto_pass, len(rows))}")
    if graded:
        print(f"Task success, my grades: {grade_pass} of {len(graded)} graded runs = "
              f"{pct(grade_pass, len(graded))}")
    if len(graded) < len(rows):
        print(f"  Not graded yet: {len(rows) - len(graded)} runs")
    if no_reason:
        print(f"  Graded with no grade_reason: {', '.join(no_reason)}")
    print(f"Consistency (same status and cited parts on every repeat): {consistent} of "
          f"{len(repeated)} tasks = {pct(consistent, len(repeated))}")
    if costs:
        print(f"\nCost per run: average ${sum(costs) / len(costs):.6f}, max ${max(costs):.6f}")
    if tin and tout:
        print(f"Tokens per run: average {sum(tin) / len(tin):,.0f} in / {sum(tout) / len(tout):,.0f} "
              f"out, max {max(tin):,.0f} in / {max(tout):,.0f} out")
    if calls:
        print(f"Model calls per run: average {sum(calls) / len(calls):.1f}, max {max(calls):g}")
    if times:
        print(f"Run time: average {sum(times) / len(times):.2f} s, median "
              f"{statistics.median(times):.2f} s, max {max(times):.2f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
