# Milestone 5 Evaluation: Database-Grounded Chatbot

AIAS 3. The grades and reasons in `evals/results/m5.csv` are my own judgment, given row by row, with no AI grading. The judgments below (how partial counts, which failures matter, the fix, how often I would ask) are mine. Claude filled in the counts and averages from the CSV and wrote the trace facts.

- **Run:** `python evals/run_evals.py` on 2026-12-12 03:04 to 03:10 UTC (Dec 11, 9:04 to 9:10 PM Central), branch `milestone-5`
- **Model:** `openai/gpt-oss-120b` on the Groq free tier. `llama-3.3-70b-versatile` returned "model_not_found" for my account, so I switched.
- **Questions:** 18 golden questions from `evals/golden_questions.csv` (7 answer, 6 answer_with_caveat, 5 should_decline)
- **Data freshness at run time:** not stale on every row (`stale` column False for all 18)
- **Summary numbers:** partial counts as 0.5

## Grades

| Grade | Count |
|---|---|
| correct | 4 |
| partial | 4 |
| wrong | 2 |
| declined_correctly | 2 |
| should_have_declined | 0 |
| declined_wrongly | 6 |

## Accuracy

- **How partial counts:** half credit. "It is not right or wrong. It is in between. So we might as well give it an in-between score."
- **Overall accuracy:** 8 of 18 = 44.4% (correct + declined_correctly + half of partial)
- **Answerable questions only:** 6 of 13 = 46.2%

## should_decline handling

- **Declined correctly:** 2 of 5 should_decline questions (GQ17, GQ18)
- **Answered when it should have declined:** 0
- **Graded declined_wrongly:** 6 in total. GQ07, GQ10 and GQ11 should have been answered. GQ13, GQ14 and GQ15 are should_decline questions where I judged the data is there and the bot should have used it.

## Cost and response time

| Measure | Value |
|---|---|
| Average cost per question (free tier) | $0.00 |
| Maximum cost per question (free tier) | $0.00 |
| Average tokens per question (in / out) | 3,093 / 146 |
| Maximum tokens per question (in / out) | 7,518 / 684 |
| Average response time | 1.94 s |
| Maximum response time | 3.99 s |

The free tier rate-limited the run (HTTP 429) several times. The runner waited and retried, and all 18 questions finished.

## Most instructive failures: one pattern

I am naming them all, because I learned from the pattern, not from one question.

- **Questions:** GQ07, GQ10, GQ11, GQ13, GQ14, GQ15
- **In my words:** "It is not the individual question that I learned on. It is the overall pattern: the data is there, but the bot was not able to find it."
- **What the trace shows:** on GQ07, GQ10, GQ11 and GQ15 the model called no data tool. On GQ13 and GQ14 it called only `get_data_freshness`. It answered "the data does not answer the question" or "I can't help with that" without looking.
- **Cause:** the model did not choose a tool. In two related cases (GQ05, GQ06) it chose a tool with too narrow a search and found less than the reference query.
- **Fix I would make:** "Broader tools and maybe a different model. It kind of depends."

Other notes from my grades:
- **GQ03 and GQ08 (racks):** the width sits in the description on some racks, not in the width field, so the bot reports "not stated" even though 19 inch racks are there.
- **GQ04 (cables):** it pulled only AC power cords, not all cable categories.

## Monthly cost estimate

On the free tier the cost is $0, so the estimate prices the same token counts on one paid model.

```
cost per question = (avg input tokens  / 1,000,000) x input price per million tokens
                  + (avg output tokens / 1,000,000) x output price per million tokens
monthly cost      = cost per question x questions per month
```

| Input | Value | Source |
|---|---|---|
| Paid model priced | Claude Haiku 5.5 | Price as used in my Implementation Brief (docs/implementation_brief.md, checked 2026-11-13). Re-check on https://platform.claude.com/docs/en/about-claude/pricing |
| Input price per million tokens | $0.10 | same |
| Output price per million tokens | $0.50 | same |
| Average input tokens per question | 3,093 | `evals/results/m5.csv` |
| Average output tokens per question | 146 | `evals/results/m5.csv` |
| Questions per month | 50 or more (my estimate) | my estimate; `docs/usage_log.md` has 3 logged uses so far |
| **Cost per question** | **$0.00038** | formula above |
| **Monthly cost** | **about $0.02 at 50 questions** | formula above |

My Implementation Brief estimated $0.33 a month at 10 questions a day with 8,000 input tokens per question. The measured input is lower (3,093 tokens), so the cost per question is about a third of that estimate.
