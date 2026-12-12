# Milestone 5 Evaluation: Database-Grounded Chatbot

TEMPLATE. AIAS 3: headings drafted by Claude Code. The grades in `evals/results/m5.csv` are my own
judgment, with no AI grading, and every number and sentence below is mine, from my grades.

- **Run:** `python evals/run_evals.py` on ____ (date, UTC), branch `milestone-5`, commit ____
- **Model:** ____ on Groq free tier (from the `model` column)
- **Questions:** ____ golden questions from `evals/golden_questions.csv` (____ answer / answer_with_caveat,
  ____ should_decline)
- **Data freshness at run time:** last successful sync ____ (`stale` column: ____)
- **Summary numbers:** `python evals/summarize_m5.py --partial-weight ____`

## Grades

| Grade | Count |
|---|---|
| correct | |
| partial | |
| wrong | |
| declined_correctly | |
| should_have_declined | |
| declined_wrongly | |

## Accuracy

- **How partial counts:** ____ (my decision, for example 0.5 or 0, and why)
- **Overall accuracy:** ____ of ____ = ____%
- **Answerable questions only:** ____ of ____ = ____%

## should_decline handling

- **Declined correctly:** ____ of ____ should_decline questions
- **Answered when it should have declined:** ____ (ids and what it said)
- **Declined when it should have answered:** ____ (ids)

## Cost and response time

| Measure | Value |
|---|---|
| Average cost per question (free tier) | $____ |
| Maximum cost per question (free tier) | $____ |
| Average tokens per question (in / out) | ____ / ____ |
| Maximum tokens per question (in / out) | ____ / ____ |
| Average response time | ____ s |
| Maximum response time | ____ s |

## Three most instructive failures

Each traced to its cause: wrong tool, bad parameter, tool bug, model misread, or missing data.

### 1. ____ (question id)

- **What it answered:**
- **What the trace shows:**
- **Cause:**
- **Fix I would make:**

### 2. ____ (question id)

- **What it answered:**
- **What the trace shows:**
- **Cause:**
- **Fix I would make:**

### 3. ____ (question id)

- **What it answered:**
- **What the trace shows:**
- **Cause:**
- **Fix I would make:**

## Monthly cost estimate

On the free tier the cost is $0, so the estimate prices the same token counts on one paid model.

```
cost per question = (avg input tokens  / 1,000,000) x input price per million tokens
                  + (avg output tokens / 1,000,000) x output price per million tokens
monthly cost      = cost per question x questions per month
```

| Input | Value | Source |
|---|---|---|
| Paid model priced | ____ | provider pricing page, URL ____, checked ____ (date) |
| Input price per million tokens | $____ | same page, verified by me |
| Output price per million tokens | $____ | same page, verified by me |
| Average input tokens per question | ____ | `evals/results/m5.csv` |
| Average output tokens per question | ____ | `evals/results/m5.csv` |
| Questions per month | ____ | `docs/usage_log.md` (how often I actually ask) |
| **Cost per question** | **$____** | formula above |
| **Monthly cost** | **$____** | formula above |

Update the cost estimate in the Implementation Brief (4.3) with this number.
