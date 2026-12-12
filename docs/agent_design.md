# Agent Design (Milestone 6)

DRAFT. AIAS 3: drafted by Claude Code from the code on branch `milestone-6`. Every claim is marked
**[VERIFY]** until I have checked it in the code or in a run. Parts marked **[ANTHONY]** are mine to write.

## Task

For a requested parts list, the agent checks current price, stock and lead time in my synced Mouser data
and proposes one consolidated Mouser order (grouped by manufacturer), each line citing the part records it
used. [VERIFY]

- Mouser is the only distributor in my data, so "vendor" here means the manufacturer. The order groups
  lines by manufacturer and the prompt asks for as few manufacturers as possible. [VERIFY]
- Commodity lines (cables, cords, "any brand" PDUs) are chosen by spec. If the first choice is out of stock
  or short, the agent may use an alternate by spec and cites the first choice it checked. [VERIFY]
- Exact model lines (a part number, or a PDU or rack asked for by model) are never substituted. If no record
  matches, the line is declined. [VERIFY]
- Stale data stops the run: if the last successful sync is older than 13 hours, code stops before the model
  is called. [VERIFY]

## Trigger

The **Run agent** button on the website's **Agent** tab, which shows only after signing in
(`signed_in()` in `app/streamlit_app.py`). The eval runner (`evals/run_agent_evals.py`) calls the same
`run_agent()` function. [VERIFY]

## Output

A row in `agent_proposals` with status `pending`: the order table, the agent's 2 to 4 sentence summary and
the evidence (one entry per requested line with the cited part record). I accept or reject it on the Agent
tab, with an optional note. Accept or reject writes only `status`, `reviewed_at` and `reviewer_note`.
Nothing is ever ordered. [VERIFY]

Every number in the order table (unit price at the ordered quantity, line total, stock, lead time, ETA,
flags such as "only 20 in stock") is read from the database by code, not written by the model. [VERIFY]

## How one run works

1. Code checks the parts list (at most 2,000 characters and 15 lines). [VERIFY]
2. Code creates the `agent_runs` row through `agent_writer` and runs `get_data_freshness`. Stale data ends
   the run as `declined` before any model call. [VERIFY]
3. The model (Groq, `LLM_MODEL`, default `openai/gpt-oss-120b`, reasoning effort low) may call the five
   read only Milestone 5 tools (`app/chat_tools.py`, as `app_reader`) and then `save_proposal`. [VERIFY]
4. Every step (model decision, tool, arguments, result summary, record IDs, tokens, cost) is appended to
   `agent_runs.steps` as it happens. [VERIFY]
5. `save_proposal` checks the format (the model may fix a format error), then code checks that every cited
   `part_id` exists (as `app_reader`) and was returned by a tool in this run. If not, nothing is saved, the
   run ends as `auto_rejected` and the reason is in the trace. [VERIFY]
6. If every line is declined, nothing is saved and the run ends as `declined`. [VERIFY]
7. Otherwise code builds the order table from the database and inserts the proposal through `agent_writer`
   (only `run_id`, `content`, `evidence`, so status is always `pending`). [VERIFY]

## Stop conditions (all in code, `app/limits.py` and `app/agent.py`)

| Limit | Value | What happens |
|---|---|---|
| Steps (model calls per run) | 8 | run ends `stopped` (`step_limit`) [VERIFY] |
| Cost per run | $0.10 at `PRICE_INPUT_PER_MTOK` / `PRICE_OUTPUT_PER_MTOK` | `stopped` (`cost_limit`). On the free tier these prices are $0, so this never trips [VERIFY] |
| Tokens per run (stand in for cost on the free tier) | 60,000 in + out | `stopped` (`token_limit`) [VERIFY] |
| Time per run | 60 seconds, including tools, database and rate limit waits | `stopped` (`time_limit`) [VERIFY] |
| Tool calls in one step | 4 | extra calls are refused and logged, not run [VERIFY] |
| Rows of a tool result the model sees | 8 | the rest are not shown (fewer tokens per minute) [VERIFY] |
| Rate limit (HTTP 429) | up to 2 waits of at most 20 s, only if the wait fits the 60 s | otherwise `failed` (`rate_limited`) [VERIFY] |
| Stale data | older than 13 hours | `declined` (`stale_data`), no model call [VERIFY] |
| Runs per signed in session | 5 | Run agent button turns off [VERIFY] |

## Should this be an agent?

[ANTHONY: one paragraph in your own words, based on your traces.]

Neutral note to help you decide (delete after writing yours): the branching does depend on what the tools
return (out of stock leads to a search for an alternate by spec, and an exact model with no record leads to
a decline), which points toward a loop. But each branch is a fixed rule that code could apply (split the
list, look up each line, take the in stock record with the most stock, decline when nothing matches), with
one LLM call only to turn the free text list into structured lines. That would be cheaper, faster and more
consistent. Your traces and `evals/results/m6.csv` show how often the model's choices differed from what
such a rule would do, and whether that difference helped. The rubric allows either answer.

## Permission proof

Roles (from `db/roles.sql` and `db/migrations/m6_agent.sql`): [VERIFY]

| Role | Agent tables | Data tables |
|---|---|---|
| `agent_writer` | select both; insert and update `agent_runs`; insert only `run_id, content, evidence` on `agent_proposals` | select only |
| `app_reader` (website) | select both; update only `status, reviewed_at, reviewer_note` on `agent_proposals` | select only |

The agent therefore cannot approve its own proposal: it has no update right on `agent_proposals` and cannot
set `status` when it inserts. Only the signed in website can change the status. [VERIFY]

Output of `python scripts/m6_role_proofs.py` against Supabase (every statement in a transaction that is
rolled back):

```
[ANTHONY: paste the full output here. Remove nothing; it never contains a connection string.]
```

[ANTHONY: one line on what you saw, for example "all four denials failed with permission denied (42501),
and the two allowed checks worked".]

## Safety layers

| Layer | What it stops |
|---|---|
| Database | agent approving or deleting anything; website changing what the agent proposed [VERIFY] |
| Code | stale data, step, cost, token and time limits, invented or unseen part IDs, bad quantities, oversize input [VERIFY] |
| Sign in | anyone without `APP_PASSWORD` running the agent or reviewing proposals [VERIFY] |
| Prompt only | choosing sensible parts, never substituting exact models, ignoring instructions inside the parts list [VERIFY] |

AI use: drafted by Claude Code (AIAS 3) from the Milestone 6 code; verified and edited by Anthony Huie.
