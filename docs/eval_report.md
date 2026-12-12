# Evaluation Report: Milestone 5 vs Now (Milestone 6, Part E)

TEMPLATE. AIAS 3: Claude Code made this template and filled the Milestone 5 column from
`docs/eval_m5.md` and `evals/results/m5.csv`. The "Now" column, the grades, the failure classes and the
fix are mine. Every number is marked **[VERIFY]** until I check it against the result file.

## How the numbers were made

- **Golden questions, now:** `python evals/run_evals.py --out evals/results/m6_golden.csv`, graded by hand
  (same grades as Milestone 5), then `python evals/summarize_m5.py --file evals/results/m6_golden.csv`.
  Partial counts as 0.5, as in Milestone 5.
- **Agent tasks:** `python evals/run_agent_evals.py` (6 tasks in `evals/agent_tasks.csv`, each run twice,
  to `evals/results/m6.csv`), graded by hand (pass or fail), then `python evals/summarize_m6.py`.
- **Model:** `openai/gpt-oss-120b` on the Groq free tier, so cost is $0; tokens are recorded. [VERIFY]

## Milestone 5 vs now

| Measure | Milestone 5 | Now | Commit |
|---|---|---|---|
| Golden question accuracy (all 18, partial = 0.5) | 44.4% (8 of 18) [VERIFY] | [ANTHONY] | M5: `7d92cc4` (graded run) [VERIFY] |
| Golden accuracy, answerable questions only | 46.2% (6 of 13) [VERIFY] | [ANTHONY] | |
| Should decline handling (declined correctly) | 2 of 5 [VERIFY] | [ANTHONY] | |
| Answered when it should have declined | 0 [VERIFY] | [ANTHONY] | |
| Agent task success (my grades; auto_check in brackets) | n/a (no agent) | [ANTHONY] | [ANTHONY: hash of "M6: parts-order agent..." after `git am`] |
| Agent consistency (same status and cited parts on both runs) | n/a | [ANTHONY] | |
| Average cost per question | $0.00 (free tier; 3,093 in / 146 out tokens) [VERIFY] | [ANTHONY] | |
| Average cost per agent run | n/a | [ANTHONY] ($0 on the free tier; give tokens too) | |
| Median response time (golden questions) | 1.80 s (computed from `evals/results/m5.csv`) [VERIFY] | [ANTHONY] | |
| Maximum response time (golden questions) | 3.99 s [VERIFY] | [ANTHONY] | |
| Average response time (golden questions) | 1.94 s [VERIFY] | [ANTHONY] | |
| Median / maximum agent run time | n/a | [ANTHONY] | |

Commit hashes change when the patches are applied with `git am`; take them from `git log --oneline` on
`milestone-6` after applying. [VERIFY]

## Failure classes

One row per failed golden question or agent run. Classes: missing data, stale data, wrong tool, bad
parameters, tool or SQL bug, model misread a correct result, should have declined, answered beyond the data.

| Item (GQ or AT id, run) | What went wrong | Class |
|---|---|---|
| [ANTHONY] | | |

**Most common class:** [ANTHONY]

## Fix for the most common class, before and after

- **Fix (file and commit):** [ANTHONY]
- **Rerun:** [ANTHONY: the command, for example `python evals/run_evals.py --ids GQ07,GQ10 --out evals/results/m6_after.csv`]

| Measure | Before | After |
|---|---|---|
| [ANTHONY] | | |

AI use: template and Milestone 5 numbers by Claude Code (AIAS 3); grades, "Now" numbers, classes and the fix
by Anthony Huie.
