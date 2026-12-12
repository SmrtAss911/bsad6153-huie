"""Ask the chatbot every golden question and save the results for grading (Milestone 5, Part D).

Run it from the project folder, with .venv active and APP_DATABASE_URL and GROQ_API_KEY in .env:

    python evals/run_evals.py                      # all golden questions -> evals/results/m5.csv
    python evals/run_evals.py --ids GQ01,GQ13      # only some questions (for a quick check)

For each question in evals/golden_questions.csv it:
  1. calls answer_question() from app/chatbot.py, the SAME function the website uses, with no
     chat history, and records the answer, every tool call with its arguments, row counts and
     IDs, input and output tokens, cost (0 on the free tier; tokens are still recorded) and
     response time;
  2. on a rate limit (HTTP 429) waits and retries, up to 3 times, with a longer wait each time;
  3. runs the question's reference_sql as app_reader (read-only) and records the correct result,
     truncated to 500 characters (questions with no reference_sql should be declined);
  4. pauses 3 seconds before the next question, to stay inside the free tier's rate limits.

The file ends with two EMPTY columns, grade and grade_reason. This script never fills them:
grading is done by hand (correct, partial, wrong, declined_correctly, should_have_declined,
declined_wrongly), with a one-line reason per row.

Each row is written as soon as its question finishes, so a stopped run keeps what it finished.
It connects with APP_DATABASE_URL only, never DATABASE_URL, and never prints a secret.
"""

import argparse
import csv
import json
import os
import sys
import time
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import psycopg
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))  # the app's modules: chatbot, chat_tools, limits

from chatbot import answer_question  # noqa: E402  (needs the path above)

QUESTIONS = ROOT / "evals" / "golden_questions.csv"
DEFAULT_OUT = ROOT / "evals" / "results" / "m5.csv"
PAUSE_SECONDS = 3
RETRY_WAITS = (20, 40, 80)      # seconds to wait before retry 1, 2 and 3 after a rate limit
REFERENCE_CHARS = 500           # the reference result is truncated to this many characters
STATEMENT_TIMEOUT = "30s"
IDS_KEPT = 20                   # record IDs kept per tool call in the CSV

COLUMNS = [
    "id", "category", "expected", "question", "answer", "outcome", "tool_calls",
    "input_tokens", "output_tokens", "cost_usd", "response_seconds", "attempts", "model",
    "stale", "reference_result", "run_at_utc", "grade", "grade_reason",
]


def to_text(value):
    """Make a database value safe for JSON: numbers and dates become text, None stays None."""
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, (Decimal, timedelta)):
        return str(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return str(value)


def run_reference(sql):
    """Run one reference query as app_reader, read-only. Returns text of at most 500 characters."""
    sql = (sql or "").strip()
    if not sql:
        return "(no reference SQL: this question should be declined)"
    try:
        with psycopg.connect(os.environ["APP_DATABASE_URL"].strip(), connect_timeout=30) as conn:
            conn.read_only = True
            conn.execute(f"set local statement_timeout = '{STATEMENT_TIMEOUT}'")
            cur = conn.execute(sql)
            columns = [d.name for d in cur.description]
            rows = cur.fetchall()
            conn.rollback()
    except psycopg.Error as error:
        # The error type only: connection errors can contain the connection string.
        return f"(reference query failed: {type(error).__name__})"
    text = json.dumps({"row_count": len(rows), "columns": columns,
                       "rows": [[to_text(v) for v in r] for r in rows]}, default=str)
    return text if len(text) <= REFERENCE_CHARS else text[: REFERENCE_CHARS - 3] + "..."


def ask_with_retry(question):
    """Call the chatbot; on a rate limit wait and retry up to len(RETRY_WAITS) times."""
    attempts = 0
    while True:
        attempts += 1
        result = answer_question(question, [])
        if result["trace"]["outcome"] != "rate_limited" or attempts > len(RETRY_WAITS):
            return result, attempts
        wait = RETRY_WAITS[attempts - 1]
        print(f"         rate limited; waiting {wait} s before retry {attempts}")
        time.sleep(wait)


def tool_calls_text(trace):
    return json.dumps([
        {
            "tool": c["tool"],
            "arguments": c["arguments"],
            "called_by": c["called_by"],
            "row_count": c["row_count"],
            "total_matching": c["total_matching"],
            "ids": c["ids"][:IDS_KEPT],
            "error": c["error"],
        }
        for c in trace["tool_calls"]
    ], default=str)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--ids", help="comma-separated question ids to run, e.g. GQ01,GQ13")
    parser.add_argument("--out", default=str(DEFAULT_OUT), help="CSV file to write")
    args = parser.parse_args()

    load_dotenv(ROOT / ".env")
    missing = [name for name in ("APP_DATABASE_URL", "GROQ_API_KEY") if not os.environ.get(name)]
    if missing:
        print(f"[FAIL] not set: {', '.join(missing)}. Add them to .env (never DATABASE_URL).")
        return 1

    with QUESTIONS.open(newline="", encoding="utf-8") as f:
        questions = list(csv.DictReader(f))
    if args.ids:
        wanted = {i.strip().upper() for i in args.ids.split(",") if i.strip()}
        questions = [q for q in questions if q["id"].upper() in wanted]
    if not questions:
        print("[FAIL] no questions to run.")
        return 1

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    outcomes = {}
    # utf-8-sig so Excel opens it with the right characters for grading.
    with out.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        for n, q in enumerate(questions, 1):
            if n > 1:
                time.sleep(PAUSE_SECONDS)
            result, attempts = ask_with_retry(q["question"])
            trace = result["trace"]
            writer.writerow({
                "id": q["id"],
                "category": q["category"],
                "expected": q["correct_behavior"].split(":")[0].strip(),
                "question": q["question"],
                "answer": result["answer"],
                "outcome": trace["outcome"],
                "tool_calls": tool_calls_text(trace),
                "input_tokens": trace["input_tokens"],
                "output_tokens": trace["output_tokens"],
                "cost_usd": f"{trace['cost_usd']:.6f}",
                "response_seconds": f"{trace['response_seconds']:.2f}",
                "attempts": attempts,
                "model": trace["model"],
                "stale": trace["stale"],
                "reference_result": run_reference(q["reference_sql"]),
                "run_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
                "grade": "",
                "grade_reason": "",
            })
            f.flush()
            outcomes[trace["outcome"]] = outcomes.get(trace["outcome"], 0) + 1
            tools = ", ".join(c["tool"] for c in trace["tool_calls"] if c["called_by"] == "model")
            print(f"[{n:>2}/{len(questions)}] {q['id']:5} {trace['outcome']:16} "
                  f"tokens {trace['input_tokens']:>6}/{trace['output_tokens']:<5} "
                  f"{trace['response_seconds']:>6.2f} s  tools: {tools or '-'}")

    print(f"\n{len(questions)} rows written to {out.relative_to(ROOT) if out.is_relative_to(ROOT) else out}")
    print("Outcomes: " + ", ".join(f"{k} {v}" for k, v in sorted(outcomes.items())))
    print("Next: fill in grade and grade_reason by hand for every row.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
