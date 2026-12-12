"""Run every agent task twice and save checkable results (Milestone 6, Part E).

Run it from the project folder, with .venv active and APP_DATABASE_URL, AGENT_DATABASE_URL and
GROQ_API_KEY in .env:

    python evals/run_agent_evals.py                    # all tasks, twice each -> evals/results/m6.csv
    python evals/run_agent_evals.py --ids AT01,AT04    # only some tasks
    python evals/run_agent_evals.py --repeats 1        # once each (a quick check)

For each task in evals/agent_tasks.csv it calls run_agent() from app/agent.py, the SAME function
the website's Run agent button calls, and records:
  * status and outcome, and whether they match expected_status;
  * the part numbers the proposal cited, and whether every must_cite part number is ordered;
  * the declined lines, and whether every must_decline text is in a declined line;
  * whether there are at least min_order_lines order lines;
  * auto_check = pass only if all of the above pass;
  * consistent_with_repeat_1 (on repeat 2 and later): same status and same cited part numbers;
  * model calls, steps, tokens, cost, seconds, run_id and proposal_id.

freshness_hours, when set on a task, replaces the 13-hour freshness limit for that task only, so a
stale-data stop can be tested without making the real data stale.

Each run really writes to the database through agent_writer: an agent_runs row, and for a
proposed run a PENDING agent_proposals row. Reject those proposals on the website when you are
done (or leave them pending); nothing is ever ordered.

On a rate limit (HTTP 429) it waits and retries the run, up to 3 times, with a longer wait each
time, and it pauses between runs to stay inside the free tier's tokens per minute.
grade and grade_reason are left EMPTY: grade every row yourself.
It never prints a secret.
"""

import argparse
import csv
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))  # the app's modules: agent, chat_tools, limits

import chat_tools  # noqa: E402
from agent import run_agent  # noqa: E402

TASKS = ROOT / "evals" / "agent_tasks.csv"
DEFAULT_OUT = ROOT / "evals" / "results" / "m6.csv"
DEFAULT_PAUSE_SECONDS = 20      # between runs: the free tier counts tokens per minute
RETRY_WAITS = (30, 60, 90)      # seconds before retry 1, 2 and 3 after a rate-limited run

COLUMNS = [
    "task_id", "repeat", "goal", "expected_status", "status", "outcome", "status_ok",
    "must_cite", "cited_part_numbers", "must_cite_ok", "must_decline", "declined_requests",
    "must_decline_ok", "min_order_lines", "order_lines", "order_lines_ok", "auto_check",
    "consistent_with_repeat_1", "run_id", "proposal_id", "model_calls", "steps",
    "tokens_in", "tokens_out", "cost_usd", "seconds", "attempts", "model", "message",
    "run_at_utc", "grade", "grade_reason",
]


def split(text):
    return [t.strip() for t in (text or "").split(";") if t.strip()]


def order_records(result):
    lines = ((result.get("evidence") or {}).get("lines")) or []
    return [ln.get("record") or {} for ln in lines if ln.get("action") != "decline"]


def cited_numbers(result):
    numbers = []
    for r in order_records(result):
        for key in ("manufacturer_part_number", "mouser_part_number"):
            if r.get(key) and r[key] not in numbers:
                numbers.append(r[key])
    return numbers


def check(task, result):
    """The success-checkable fields for one run."""
    expected = task["expected_status"].strip()
    status_ok = result["status"] == expected

    must_cite = split(task["must_cite"])
    cited = {n.upper() for n in cited_numbers(result)}
    must_cite_ok = all(m.upper() in cited for m in must_cite)

    must_decline = split(task["must_decline"])
    declined = result.get("declined_requests") or []
    if result["status"] == "declined" and result["outcome"] in ("stale_data", "no_proposal"):
        # The whole run stopped or declined, so every requested line was declined.
        declined_text = task["goal"].upper()
    else:
        declined_text = " | ".join(declined).upper()
    must_decline_ok = all(m.upper() in declined_text for m in must_decline)

    min_lines = int(task["min_order_lines"] or 0)
    order_lines = len(order_records(result))
    order_lines_ok = order_lines >= min_lines

    passed = status_ok and must_cite_ok and must_decline_ok and order_lines_ok
    return {
        "status_ok": status_ok, "must_cite_ok": must_cite_ok, "must_decline_ok": must_decline_ok,
        "order_lines": order_lines, "order_lines_ok": order_lines_ok,
        "auto_check": "pass" if passed else "fail",
    }


def run_with_retry(goal):
    attempts = 0
    while True:
        attempts += 1
        result = run_agent(goal)
        if result["outcome"] != "rate_limited" or attempts > len(RETRY_WAITS):
            return result, attempts
        wait = RETRY_WAITS[attempts - 1]
        print(f"         rate limited; waiting {wait} s before retry {attempts}")
        time.sleep(wait)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--ids", help="comma-separated task ids, e.g. AT01,AT04")
    parser.add_argument("--repeats", type=int, default=2, help="runs per task (default 2)")
    parser.add_argument("--pause", type=float, default=DEFAULT_PAUSE_SECONDS,
                        help=f"seconds between runs (default {DEFAULT_PAUSE_SECONDS})")
    parser.add_argument("--out", default=str(DEFAULT_OUT), help="CSV file to write")
    args = parser.parse_args()

    load_dotenv(ROOT / ".env")
    missing = [n for n in ("APP_DATABASE_URL", "AGENT_DATABASE_URL", "GROQ_API_KEY")
               if not os.environ.get(n)]
    if missing:
        print(f"[FAIL] not set: {', '.join(missing)}. Add them to .env (never DATABASE_URL).")
        return 1

    with TASKS.open(newline="", encoding="utf-8") as f:
        tasks = list(csv.DictReader(f))
    if args.ids:
        wanted = {i.strip().upper() for i in args.ids.split(",") if i.strip()}
        tasks = [t for t in tasks if t["task_id"].upper() in wanted]
    if not tasks:
        print("[FAIL] no tasks to run.")
        return 1

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    default_freshness = chat_tools.FRESHNESS_HOURS
    passes = runs = 0
    with out.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        for task in tasks:
            first = None
            for repeat in range(1, args.repeats + 1):
                if runs:
                    time.sleep(args.pause)
                runs += 1
                # A task may set its own freshness limit (the stale-data stop case).
                chat_tools.FRESHNESS_HOURS = (float(task["freshness_hours"])
                                              if task["freshness_hours"].strip()
                                              else default_freshness)
                try:
                    result, attempts = run_with_retry(task["goal"])
                finally:
                    chat_tools.FRESHNESS_HOURS = default_freshness
                checks = check(task, result)
                cited = cited_numbers(result)
                if repeat == 1:
                    first = (result["status"], sorted(cited))
                    consistent = ""
                else:
                    consistent = first == (result["status"], sorted(cited))
                passes += checks["auto_check"] == "pass"
                writer.writerow({
                    "task_id": task["task_id"],
                    "repeat": repeat,
                    "goal": task["goal"],
                    "expected_status": task["expected_status"],
                    "status": result["status"],
                    "outcome": result["outcome"],
                    "must_cite": task["must_cite"],
                    "cited_part_numbers": ";".join(cited),
                    "must_decline": task["must_decline"],
                    "declined_requests": " | ".join(result.get("declined_requests") or []),
                    "min_order_lines": task["min_order_lines"],
                    "consistent_with_repeat_1": consistent,
                    "run_id": result["run_id"] or "",
                    "proposal_id": result["proposal_id"] or "",
                    "model_calls": result["model_calls"],
                    "steps": len(result["steps"]),
                    "tokens_in": result["tokens_in"],
                    "tokens_out": result["tokens_out"],
                    "cost_usd": f"{result['cost_usd']:.6f}",
                    "seconds": f"{result['seconds']:.2f}",
                    "attempts": attempts,
                    "model": result["model"],
                    "message": result["message"][:300],
                    "run_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
                    "grade": "",
                    "grade_reason": "",
                    **checks,
                })
                f.flush()
                print(f"{task['task_id']} #{repeat}: {result['status']:13} {result['outcome']:22} "
                      f"auto_check {checks['auto_check']:4}  calls {result['model_calls']}  "
                      f"tokens {result['tokens_in']:>6}/{result['tokens_out']:<5} "
                      f"{result['seconds']:>6.2f} s  run {result['run_id']}")

    print(f"\n{runs} runs written to {out.relative_to(ROOT) if out.is_relative_to(ROOT) else out}")
    print(f"auto_check passed {passes} of {runs}. Next: fill in grade and grade_reason by hand.")
    print("Pending proposals from this run are on the website's Agent tab; reject them there.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
