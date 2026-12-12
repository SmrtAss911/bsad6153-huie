"""Print one agent run's trace as a Markdown step table, for docs/agent_traces.md (Milestone 6).

    python scripts/export_agent_trace.py --list            # the 10 newest runs
    python scripts/export_agent_trace.py --run-id 12       # one run's trace as a Markdown table

It reads agent_runs as the read-only app_reader role (APP_DATABASE_URL) and never prints a
connection string. The two judgment columns are left EMPTY for you to fill in.
"""

import argparse
import json
import os
import sys

import psycopg
from dotenv import load_dotenv


def cell(value, limit=160):
    if value is None or value == [] or value == {}:
        return ""
    text = value if isinstance(value, str) else json.dumps(value, default=str)
    text = text.replace("|", "\\|").replace("\n", " ")
    return text if len(text) <= limit else text[: limit - 3] + "..."


def what(step):
    if step.get("kind") == "end":
        return f"{step.get('status')} ({step.get('outcome')})"
    return step.get("tool") or ", ".join(step.get("decision") or []) or step.get("check") or ""


def detail(step):
    kind = step.get("kind")
    if kind == "start":
        return step.get("goal")
    if kind == "model":
        return step.get("text") or f"finish_reason {step.get('finish_reason')}"
    if kind == "check":
        return (f"passed={step.get('passed')} missing={step.get('missing')} "
                f"not_returned={step.get('not_returned_by_a_tool')}")
    if kind == "saved":
        return f"proposal {step.get('proposal_id')} saved as pending, total ${step.get('estimated_total_usd')}"
    return step.get("result") or step.get("reason") or step.get("message")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--run-id", type=int)
    parser.add_argument("--list", action="store_true")
    args = parser.parse_args()
    load_dotenv()
    url = os.environ.get("APP_DATABASE_URL", "").strip()
    if not url:
        print("[FAIL] APP_DATABASE_URL is not set.")
        return 1
    try:
        conn = psycopg.connect(url, connect_timeout=15)
    except psycopg.Error as error:
        print(f"[FAIL] could not connect: {type(error).__name__}")
        return 1
    with conn:
        conn.read_only = True
        if args.list or not args.run_id:
            for r in conn.execute(
                    "select run_id, started_at, status, tokens_in, tokens_out, "
                    "jsonb_array_length(steps), left(replace(goal, chr(10), ' / '), 70) "
                    "from agent_runs order by run_id desc limit 10").fetchall():
                print(f"run {r[0]:>4}  {r[1]:%Y-%m-%d %H:%M}  {r[2]:13} tokens {r[3]}/{r[4]}  "
                      f"steps {r[5]:>2}  {r[6]}")
            return 0
        row = conn.execute("select goal, status, steps, tokens_in, tokens_out, cost_usd, "
                           "started_at, finished_at from agent_runs where run_id = %s",
                           (args.run_id,)).fetchone()
    if not row:
        print(f"[FAIL] no run {args.run_id}")
        return 1
    goal, status, steps, tin, tout, cost, started, finished = row
    seconds = (finished - started).total_seconds() if finished else None
    print(f"### Run {args.run_id}: {status}\n")
    print("Parts list: " + " / ".join(goal.splitlines()))
    print(f"\nTokens in/out {tin:,}/{tout:,} · cost ${cost} · "
          f"{f'{seconds:.1f} s' if seconds is not None else 'not finished'}\n")
    print("| # | Time (s) | Kind | By | What | Arguments | Result | IDs | Tokens in/out "
          "| Sensible? (my judgment) | Wasted step / wrong tool / misread? (my judgment) |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    for s in steps:
        by = s.get("called_by") or ("model" if s.get("kind") == "model" else "code")
        tokens = f"{s['tokens_in']}/{s['tokens_out']}" if s.get("kind") == "model" else ""
        print(f"| {s.get('n')} | {s.get('t')} | {s.get('kind')} | {by} | {cell(what(s))} | "
              f"{cell(s.get('arguments'))} | {cell(detail(s))} | {cell(s.get('ids') or s.get('cited'))} "
              f"| {tokens} |  |  |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
