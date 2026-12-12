# Evaluation Report: Milestone 5 vs Now (Milestone 6, Part E)

AIAS 3: Claude Code built this report from the result files. The golden-question grades are mine (no AI grading).

## How the numbers were made

- **Golden questions, now:** `python evals/run_evals.py --out evals/results/m6_golden.csv` on Dec 12, 2026 (`openai/gpt-oss-120b`), graded by me row by row, partial = 0.5 as in Milestone 5. Where the bot answered the same way as in Milestone 5, I kept my Milestone 5 grade (marked "Same as M5").
- **Agent tasks:** `python evals/run_agent_evals.py` (6 tasks in `evals/agent_tasks.csv`, each run twice) to `evals/results/m6.csv` on `openai/gpt-oss-120b`. Five runs hit the Groq free-tier rate limit, so AT03, AT04 and AT06 were rerun on `openai/gpt-oss-20b` to `evals/results/m6_retry_20b.csv`. Pass = the code's auto check (status, cited parts, declined lines, order lines). I accept the auto check as my agent grade.
- **Cost:** Groq free tier, $0; tokens recorded.

## Milestone 5 vs now

| Measure | Milestone 5 | Now |
|---|---|---|
| Golden accuracy (all 18, partial = 0.5) | 44.4% (8 of 18) | 38.9% (7 of 18) |
| Golden accuracy, answerable questions only | 46.2% (6 of 13) | 30.8% (4 of 13) |
| Should decline, declined correctly | 2 of 5 | 3 of 5 |
| Answered when it should have declined | 0 | 0 |
| Agent task success (auto check) | n/a | 11 of 18 runs; 11 of 11 that completed (5 rate-limited, 2 provider errors on AT04) |
| Agent consistency (same status and parts on both runs) | n/a | 4 of 5 tasks with two completed runs (AT02 picked a black cable on run 1 and a white one on run 2) |
| Average cost per question | $0.00 (3,093 in / 146 out tokens) | $0.00 (2,842 in / 122 out tokens) |
| Average cost per agent run | n/a | $0.00 (6,248 in / 368 out tokens, completed runs) |
| Median response time, golden | 1.80 s | 1.08 s |
| Maximum response time, golden | 3.99 s | 4.28 s |
| Average response time, golden | 1.94 s | 1.65 s |
| Median / maximum agent run time | n/a | 5.42 s / 11.10 s (completed runs) |

The chatbot code did not change between Milestone 5 and the golden rerun, so the drop is the model behaving differently from run to run (GQ08 and GQ16 got worse; GQ13 got better).

## Failure classes (golden rerun)

| Item | What went wrong | Class |
|---|---|---|
| GQ07, GQ10, GQ11, GQ14, GQ15 | Answered "the data does not answer" with no data tool called | wrong tool (no tool) |
| GQ08, GQ12, GQ16 | Only the freshness check, no data lookup | wrong tool (no data tool) |
| GQ02 | Said it could not count; no tool called | wrong tool (no tool) |
| GQ04 | Counted one cable category, not all three | bad parameters |
| GQ06 | Looked at fiber assemblies with no search text; said there are no SFPs | bad parameters |
| GQ05 | Searched Cat6A but said there were no prices | model misread a correct result [VERIFY] |
| GQ03 | 19 inch widths sit in the description, not the width field | missing data |
| AT04 (20b, 2 runs) | Groq rejected the tool call | tool or provider error |

**Most common class:** wrong tool: the bot answers without calling a data tool (9 of 13 golden failures). This matches my Milestone 5 finding: "the data is there, but the bot was not able to find it."

## Fix for the most common class

- **First try:** `tool_choice="required"` on the first model call. Groq returned HTTP 400 for all 9 questions (`evals/results/m6_fix_rerun.csv`, all `provider_error`), so I replaced it.
- **Fix:** if the model answers before any data lookup, code reminds it once to call the data tool that fits, then accepts whatever it says next (`app/chatbot.py`, switch `FORCE_TOOL_FIRST` and text `LOOKUP_NUDGE` in `app/limits.py`). The trace marks a reminded answer with `nudged`. A 400 now also logs Groq's error code, without the message text.
- **Second rerun** (`evals/results/m6_fix_rerun2.csv`): all 9 answered, but only 3 used a parts tool (GQ02, GQ08, GQ14). The other 6 called `get_data_freshness` to satisfy the reminder, likely because the prompt said "call get_data_freshness first".
- **Tightened:** the model no longer sees `get_data_freshness` (code already runs it and adds the stale warning), and the prompt now says to call the data tool that fits before answering.
- **Final rerun:** the 9 "wrong tool" questions (GQ02, GQ07, GQ08, GQ10, GQ11, GQ12, GQ14, GQ15, GQ16) with `python evals/run_evals.py --ids GQ02,GQ07,GQ08,GQ10,GQ11,GQ12,GQ14,GQ15,GQ16 --out evals/results/m6_fix_rerun3.csv`.
- **Result, graded by me** (`evals/results/m6_fix_rerun3.csv`, `python evals/summarize_m5.py --file evals/results/m6_fix_rerun3.csv`):

| The 9 "wrong tool" questions | Before the fix (golden rerun) | After the fix |
|---|---|---|
| Correct | 0 | 1 (GQ02) |
| Partial | 2 | 1 (GQ12) |
| Wrong | 1 | 1 (GQ08) |
| Declined correctly | 0 | 1 (GQ14) |
| Declined wrongly | 6 | 5 |
| Used a parts tool | 0 of 9 | 2 of 9 (GQ02, GQ12) |

- **All 18 golden questions with these 9 regraded:** 8.5 of 18 = 47.2% (was 38.9%); answerable 4.5 of 13 = 34.6% (was 30.8%); should decline handled right 4 of 5 (was 3 of 5). GQ14 moved to declined correctly because I followed the golden label this time; without that change it is 7.5 of 18 = 41.7%.
- **What is left:** the bot now looks before it answers only some of the time, and still declines when no tool fits. GQ10 (SFPs) and GQ11 (tariffs) have no tool that searches that data, so the next fix is broader tools, which matches my Milestone 5 finding.

AI use: report built by Claude Code (AIAS 3) from the result files; golden grades and judgments by Anthony Huie.
