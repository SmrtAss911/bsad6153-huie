"""Summarize evals/results/m5.csv AFTER you have graded it by hand (Milestone 5, Part D).

    python evals/summarize_m5.py                       # partial counts as half (0.5)
    python evals/summarize_m5.py --partial-weight 0    # partial counts as wrong
    python evals/summarize_m5.py --file evals/results/m6_golden.csv   # the Milestone 6 rerun

It only counts the grade column you filled in; it never grades. Allowed grades:
correct, partial, wrong, declined_correctly, should_have_declined, declined_wrongly.
How much a partial counts is your decision: say which weight you used in docs/eval_m5.md.
"""

import argparse
import csv
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_IN = ROOT / "evals" / "results" / "m5.csv"
GRADES = ("correct", "partial", "wrong", "declined_correctly", "should_have_declined",
          "declined_wrongly")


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
    parser.add_argument("--partial-weight", type=float, default=0.5,
                        help="how much a 'partial' grade counts toward accuracy (0 to 1)")
    args = parser.parse_args()
    if not 0 <= args.partial_weight <= 1:
        print("[FAIL] --partial-weight must be from 0 to 1")
        return 1

    with open(args.file, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        print("[FAIL] no rows")
        return 1

    blank = [r["id"] for r in rows if not r["grade"].strip()]
    unknown = [f"{r['id']}={r['grade']}" for r in rows
               if r["grade"].strip() and r["grade"].strip() not in GRADES]
    no_reason = [r["id"] for r in rows if r["grade"].strip() and not r["grade_reason"].strip()]
    graded = [r for r in rows if r["grade"].strip() in GRADES]

    counts = {g: sum(r["grade"].strip() == g for r in graded) for g in GRADES}
    score = (counts["correct"] + counts["declined_correctly"]
             + args.partial_weight * counts["partial"])

    should_decline = [r for r in graded if r["expected"] == "should_decline"]
    answerable = [r for r in graded if r["expected"] != "should_decline"]
    ans_score = sum(1 if r["grade"].strip() == "correct"
                    else args.partial_weight if r["grade"].strip() == "partial"
                    else 0 for r in answerable)
    declined_ok = sum(r["grade"].strip() == "declined_correctly" for r in should_decline)

    costs = [c for c in (number(r["cost_usd"]) for r in rows) if c is not None]
    times = [t for t in (number(r["response_seconds"]) for r in rows) if t is not None]
    tokens_in = [t for t in (number(r["input_tokens"]) for r in rows) if t is not None]
    tokens_out = [t for t in (number(r["output_tokens"]) for r in rows) if t is not None]

    print(f"File: {args.file}")
    print(f"Rows: {len(rows)}, graded: {len(graded)}")
    if blank:
        print(f"  Not graded yet: {', '.join(blank)}")
    if unknown:
        print(f"  Unknown grades (fix these): {', '.join(unknown)}")
    if no_reason:
        print(f"  Graded with no grade_reason: {', '.join(no_reason)}")
    print("\nGrades: " + ", ".join(f"{g} {n}" for g, n in counts.items()))
    print(f"Accuracy, all graded (partial = {args.partial_weight:g}): "
          f"{score:g} of {len(graded)} = {pct(score, len(graded))}")
    print(f"Accuracy, answerable questions: {ans_score:g} of {len(answerable)} = "
          f"{pct(ans_score, len(answerable))}")
    print(f"Should-decline questions declined correctly: {declined_ok} of {len(should_decline)} = "
          f"{pct(declined_ok, len(should_decline))}")
    if costs:
        print(f"\nCost per question: average ${sum(costs) / len(costs):.6f}, max ${max(costs):.6f}")
    if tokens_in and tokens_out:
        print(f"Tokens per question: average {sum(tokens_in) / len(tokens_in):,.0f} in / "
              f"{sum(tokens_out) / len(tokens_out):,.0f} out, "
              f"max {max(tokens_in):,.0f} in / {max(tokens_out):,.0f} out")
    if times:
        print(f"Response time: average {sum(times) / len(times):.2f} s, "
              f"median {statistics.median(times):.2f} s, max {max(times):.2f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
