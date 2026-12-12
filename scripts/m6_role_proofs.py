"""Milestone 6 permission proof: the agent can propose but never decide.

Run it from the project folder, with .venv active and AGENT_DATABASE_URL and APP_DATABASE_URL in
.env (after db/migrations/m6_agent.sql has run and the agent_writer password is set):

    python scripts/m6_role_proofs.py

Every statement runs inside its own transaction that is ALWAYS rolled back, so nothing is kept,
even a statement that is allowed. The four required denials:

  1. agent_writer  DELETE from parts                                   -> must fail
  2. agent_writer  UPDATE agent_proposals SET status = 'accepted'       -> must fail
  3. agent_writer  INSERT into agent_proposals with status 'accepted'   -> must fail
  4. app_reader    UPDATE agent_proposals SET content                   -> must fail

Then two checks that the roles can still do their jobs (also rolled back):

  5. agent_writer  INSERT a run and a pending proposal (run_id, content, evidence only) -> allowed
  6. app_reader    UPDATE a proposal's status, reviewed_at, reviewer_note               -> allowed

It prints each role, SQL statement and the exact database message. It never prints a connection
string. Paste the output into docs/agent_design.md under "Permission proof".
Exit code 0 means every result was as expected; 1 means at least one was not.
"""

import os
import sys
from datetime import datetime, timezone

import psycopg
from dotenv import load_dotenv

DENIALS = [
    ("AGENT_DATABASE_URL", "1. agent_writer cannot delete part data",
     "delete from parts where part_id = (select min(part_id) from parts)"),
    ("AGENT_DATABASE_URL", "2. agent_writer cannot approve a proposal",
     "update agent_proposals set status = 'accepted', reviewed_at = now() "
     "where proposal_id = (select max(proposal_id) from agent_proposals)"),
    ("AGENT_DATABASE_URL", "3. agent_writer cannot insert a proposal that is already accepted",
     "insert into agent_proposals (run_id, content, evidence, status) "
     "values ((select max(run_id) from agent_runs), 'role proof', '{}'::jsonb, 'accepted')"),
    ("APP_DATABASE_URL", "4. app_reader cannot change what the agent proposed",
     "update agent_proposals set content = 'changed by app_reader' "
     "where proposal_id = (select max(proposal_id) from agent_proposals)"),
]

ALLOWED = [
    ("AGENT_DATABASE_URL", "5. agent_writer can log a run and propose (status defaults to pending)",
     [
         "insert into agent_runs (goal) values ('role proof run') returning run_id",
         "insert into agent_proposals (run_id, content, evidence) "
         "values ((select max(run_id) from agent_runs), 'role proof', '{\"lines\": []}'::jsonb) "
         "returning proposal_id, status",
     ]),
    ("APP_DATABASE_URL", "6. app_reader can review a proposal (status, reviewed_at, reviewer_note)",
     [
         "update agent_proposals set status = 'rejected', reviewed_at = now(), "
         "reviewer_note = 'role proof' "
         "where proposal_id = (select max(proposal_id) from agent_proposals) "
         "returning proposal_id, status",
     ]),
]


def show_sql(sql):
    print(f"    SQL> {sql};")


def connect(env_name):
    url = os.environ.get(env_name, "").strip()
    if not url:
        print(f"[FAIL] {env_name} is not set. Add it to .env.")
        return None
    try:
        return psycopg.connect(url, connect_timeout=15)
    except psycopg.Error as error:
        # The type only: a connection error's text can contain the connection string.
        print(f"[FAIL] could not connect with {env_name}: {type(error).__name__}")
        return None


def main():
    load_dotenv()
    print("Milestone 6 permission proof, "
          f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M:%S} UTC. Every transaction is rolled back.")
    conns = {name: connect(name) for name in ("AGENT_DATABASE_URL", "APP_DATABASE_URL")}
    if not all(conns.values()):
        return 1

    ok = True
    for name, conn in conns.items():
        user = conn.execute("select current_user").fetchone()[0]
        conn.rollback()
        print(f"{name} connects as: {user}")

    print("\nRequired denials (each must fail):")
    for env_name, title, sql in DENIALS:
        conn = conns[env_name]
        user = conn.execute("select current_user").fetchone()[0]
        print(f"\n{title}\n    role: {user}\n    BEGIN;")
        show_sql(sql)
        try:
            cur = conn.execute(sql)
            print(f"    result: ALLOWED ({cur.rowcount} row(s))   <-- NOT EXPECTED")
            ok = False
        except psycopg.errors.InsufficientPrivilege as error:
            first_line = str(error).strip().splitlines()[0]
            print(f"    ERROR:  {first_line}")
            print(f"    (SQLSTATE {error.sqlstate}, {type(error).__name__})  -> denied as expected")
        except psycopg.Error as error:
            # Failed for another reason (for example a constraint), which proves nothing.
            first_line = str(error).strip().splitlines()[0]
            print(f"    ERROR:  {first_line}")
            print(f"    (SQLSTATE {error.sqlstate}, {type(error).__name__})  <-- NOT a permission "
                  "denial, so this proves nothing")
            ok = False
        finally:
            conn.rollback()
            print("    ROLLBACK;")

    print("\nThe roles can still do their jobs (rolled back, nothing kept):")
    for env_name, title, statements in ALLOWED:
        conn = conns[env_name]
        user = conn.execute("select current_user").fetchone()[0]
        print(f"\n{title}\n    role: {user}\n    BEGIN;")
        try:
            for sql in statements:
                show_sql(sql)
                cur = conn.execute(sql)
                rows = cur.fetchall() if cur.description else []
                print(f"    result: allowed, {cur.rowcount} row(s) {rows}")
            if env_name == "APP_DATABASE_URL" and cur.rowcount == 0:
                print("    (no proposal exists yet, so 0 rows changed; run the agent once and "
                      "rerun this script to see 1 row)")
        except psycopg.Error as error:
            first_line = str(error).strip().splitlines()[0]
            print(f"    ERROR:  {first_line}   <-- NOT EXPECTED")
            ok = False
        finally:
            conn.rollback()
            print("    ROLLBACK;")

    for conn in conns.values():
        conn.close()
    print("\n" + ("[OK] all six results were as expected." if ok
                  else "[FAIL] at least one result was not as expected (marked above)."))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
