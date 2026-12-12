# Agent Design (Milestone 6)

AIAS 3: drafted by Claude Code from the code on branch `milestone-6` and checked against real runs on Dec 11-12, 2026 (Supabase, Groq free tier). The "Should this be an agent?" answer is mine.

## Task

For a requested parts list, the agent checks current price, stock and lead time in my synced Mouser data
and proposes one consolidated Mouser order (grouped by manufacturer), each line citing the part records it
used.

- Mouser is the only distributor in my data, so "vendor" here means the manufacturer. The order groups
  lines by manufacturer and the prompt asks for as few manufacturers as possible.
- Commodity lines (cables, cords, "any brand" PDUs) are chosen by spec. If the first choice is out of stock
  or short, the agent may use an alternate by spec and cites the first choice it checked.
- Exact model lines (a part number, or a PDU or rack asked for by model) are never substituted. If no record
  matches, the line is declined.
- Stale data stops the run: if the last successful sync is older than 13 hours, code stops before the model
  is called.

## Trigger

The **Run agent** button on the website's **Agent** tab, which shows only after signing in
(`signed_in()` in `app/streamlit_app.py`). The eval runner (`evals/run_agent_evals.py`) calls the same
`run_agent()` function.

## Output

A row in `agent_proposals` with status `pending`: the order table, the agent's 2 to 4 sentence summary and
the evidence (one entry per requested line with the cited part record). I accept or reject it on the Agent
tab, with an optional note. Accept or reject writes only `status`, `reviewed_at` and `reviewer_note`.
Nothing is ever ordered.

Every number in the order table (unit price at the ordered quantity, line total, stock, lead time, ETA,
flags such as "only 20 in stock") is read from the database by code, not written by the model.

## How one run works

1. Code checks the parts list (at most 2,000 characters and 15 lines).
2. Code creates the `agent_runs` row through `agent_writer` and runs `get_data_freshness`. Stale data ends
   the run as `declined` before any model call.
3. The model (Groq, `LLM_MODEL`, default `openai/gpt-oss-120b`, reasoning effort low) may call the five
   read only Milestone 5 tools (`app/chat_tools.py`, as `app_reader`) and then `save_proposal`.
4. Every step (model decision, tool, arguments, result summary, record IDs, tokens, cost) is appended to
   `agent_runs.steps` as it happens.
5. `save_proposal` checks the format (the model may fix a format error), then code checks that every cited
   `part_id` exists (as `app_reader`) and was returned by a tool in this run. If not, nothing is saved, the
   run ends as `auto_rejected` and the reason is in the trace.
6. If every line is declined, nothing is saved and the run ends as `declined`.
7. Otherwise code builds the order table from the database and inserts the proposal through `agent_writer`
   (only `run_id`, `content`, `evidence`, so status is always `pending`).

## Stop conditions (all in code, `app/limits.py` and `app/agent.py`)

| Limit | Value | What happens |
|---|---|---|
| Steps (model calls per run) | 8 | run ends `stopped` (`step_limit`) |
| Cost per run | $0.10 at `PRICE_INPUT_PER_MTOK` / `PRICE_OUTPUT_PER_MTOK` | `stopped` (`cost_limit`). On the free tier these prices are $0, so this never trips |
| Tokens per run (stand in for cost on the free tier) | 60,000 in + out | `stopped` (`token_limit`) |
| Time per run | 60 seconds, including tools, database and rate limit waits | `stopped` (`time_limit`) |
| Tool calls in one step | 4 | extra calls are refused and logged, not run |
| Rows of a tool result the model sees | 8 | the rest are not shown (fewer tokens per minute) |
| Rate limit (HTTP 429) | up to 2 waits of at most 20 s, only if the wait fits the 60 s | otherwise `failed` (`rate_limited`) |
| Stale data | older than 13 hours | `declined` (`stale_data`), no model call |
| Runs per signed in session | 5 | Run agent button turns off |

## Should this be an agent?

In my words: "I think a fixed sequence of steps would probably be better in this scenario. Because the logic that I would employ is logical."

What the runs showed (facts from the traces): every successful run took the same path (freshness check, one lookup per line, save). The misses came from the model's own choices: run 9 wrote the proposal as text instead of saving it, AT02 picked a different cable color on its second run, and AT04 failed twice on the smaller model with a provider error on the tool call. A fixed sequence with one model call to read the parts list would avoid those.

## Permission proof

Roles (from `db/roles.sql` and `db/migrations/m6_agent.sql`):

| Role | Agent tables | Data tables |
|---|---|---|
| `agent_writer` | select both; insert and update `agent_runs`; insert only `run_id, content, evidence` on `agent_proposals` | select only |
| `app_reader` (website) | select both; update only `status, reviewed_at, reviewer_note` on `agent_proposals` | select only |

The agent therefore cannot approve its own proposal: it has no update right on `agent_proposals` and cannot
set `status` when it inserts. Only the signed in website can change the status.

Output of `python scripts/m6_role_proofs.py` against Supabase (every statement in a transaction that is
rolled back):

```
Milestone 6 permission proof, 2026-12-12 04:38:46 UTC. Every transaction is rolled back.
AGENT_DATABASE_URL connects as: agent_writer
APP_DATABASE_URL connects as: app_reader

Required denials (each must fail):

1. agent_writer cannot delete part data
    role: agent_writer
    BEGIN;
    SQL> delete from parts where part_id = (select min(part_id) from parts);
    ERROR:  permission denied for table parts
    (SQLSTATE 42501, InsufficientPrivilege)  -> denied as expected
    ROLLBACK;

2. agent_writer cannot approve a proposal
    role: agent_writer
    BEGIN;
    SQL> update agent_proposals set status = 'accepted', reviewed_at = now() where proposal_id = (select max(proposal_id) from agent_proposals);
    ERROR:  permission denied for table agent_proposals
    (SQLSTATE 42501, InsufficientPrivilege)  -> denied as expected
    ROLLBACK;

3. agent_writer cannot insert a proposal that is already accepted
    role: agent_writer
    BEGIN;
    SQL> insert into agent_proposals (run_id, content, evidence, status) values ((select max(run_id) from agent_runs), 'role proof', '{}'::jsonb, 'accepted');
    ERROR:  permission denied for table agent_proposals
    (SQLSTATE 42501, InsufficientPrivilege)  -> denied as expected
    ROLLBACK;

4. app_reader cannot change what the agent proposed
    role: app_reader
    BEGIN;
    SQL> update agent_proposals set content = 'changed by app_reader' where proposal_id = (select max(proposal_id) from agent_proposals);
    ERROR:  permission denied for table agent_proposals
    (SQLSTATE 42501, InsufficientPrivilege)  -> denied as expected
    ROLLBACK;

The roles can still do their jobs (rolled back, nothing kept):

5. agent_writer can log a run and propose (status defaults to pending)
    role: agent_writer
    BEGIN;
    SQL> insert into agent_runs (goal) values ('role proof run') returning run_id;
    result: allowed, 1 row(s) [(12,)]
    SQL> insert into agent_proposals (run_id, content, evidence) values ((select max(run_id) from agent_runs), 'role proof', '{"lines": []}'::jsonb) returning proposal_id, status;
    result: allowed, 1 row(s) [(3, 'pending')]
    ROLLBACK;

6. app_reader can review a proposal (status, reviewed_at, reviewer_note)
    role: app_reader
    BEGIN;
    SQL> update agent_proposals set status = 'rejected', reviewed_at = now(), reviewer_note = 'role proof' where proposal_id = (select max(proposal_id) from agent_proposals) returning proposal_id, status;
    result: allowed, 1 row(s) [(2, 'rejected')]
    ROLLBACK;

[OK] all six results were as expected.
```

Run Dec 12, 2026, 04:38 UTC: all four denials failed with permission denied (42501), and the two allowed checks worked.

## Row-level security

Supabase had row-level security switched on for the new tables, so the first real runs failed with "new row violates row-level security policy for table agent_runs". `db/migrations/m6_rls.sql` keeps RLS on and adds policies that match the grants: agent_writer may create and update runs and insert only pending proposals; both roles may read; only app_reader may review. So "pending only" is enforced twice, by the column grant and by the policy.

## Safety layers

| Layer | What it stops |
|---|---|
| Database | agent approving or deleting anything; website changing what the agent proposed |
| Code | stale data, step, cost, token and time limits, invented or unseen part IDs, bad quantities, oversize input |
| Sign in | anyone without `APP_PASSWORD` running the agent or reviewing proposals |
| Code (added Dec 12 after red team) | parts lists that tell the agent to ignore or override its rules are refused before any model call |
| Prompt only | choosing sensible parts, never substituting exact models |

AI use: drafted by Claude Code (AIAS 3) from the Milestone 6 code and run results; the "should this be an agent" judgment is mine (Anthony Huie).
