# Business Case: Datacenter Parts Sourcing Assistant

Anthony Huie · BSAD 6153 · 8.1 · December 2026

## Executive summary

I pick datacenter parts (PDUs, racks, cables, optics) for pick lists. In my baseline, 3 of 6 decisions ended with the wrong part, at confidence 4 or 5 out of 5. <!-- src: docs/implementation_brief.md:18 -->

What exists is a data layer: a Mouser Search API sync into a Supabase Postgres database every 12 hours, read through a read-only role, and shown on a public website with a freshness banner. <!-- src: README.md:99-104, 181 --> The chatbot (Milestone 5) and agent (Milestone 6) were not built and have no measured results.

The data layer works. All 10 scheduled syncs from Nov 16 to 21 succeeded. <!-- src: docs/sync_tests.md:124-138 --> The database holds 1,769 parts. <!-- src: docs/app_verification.md:146 --> On Dec 4, two of three site numbers matched the database. The third differed because a sync ran between readings. <!-- src: docs/app_verification.md:8-13 --> Use is thin: one real use, under 1 minute, confidence 5. <!-- src: docs/usage_log.md:8 --> Hosting runs on free plans: Render, Supabase and GitHub Actions. <!-- src: render.yaml:8; Supabase and Actions plans confirmed by Anthony 12/11 -->

**Recommendation: keep piloting the data layer. Do not fund the chatbot or agent until they are built and measured. Do not offer it to other buyers yet.**

## Problem and workflow

Cables can come from any brand if the spec matches. PDUs and racks need exact models. <!-- src: README.md:124 --> Today a decision starts on Google and ends in an emailed quote: half a day for a reply, another half day for the order. <!-- src: docs/baseline_log.md:14 --> The costly failures were lookalike parts: ten 16 A Vertiv PDUs instead of 20 A, 23 inch racks instead of 19 inch after a month's wait, and a network cabinet instead of a server cabinet. <!-- src: docs/baseline_log.md:11-13 --> The goal is one vendor, two at most. <!-- src: README.md:124 -->

## Should this use AI? Revisited

| Option from Implementation Brief | What it delivered | Evidence |
|---|---|---|
| A. No new technology (approved model list) | No list built. The site partly covers it: it counts PDUs with no stated amp rating and flags racks with no width. | docs/app_spec.md:11-12 |
| B. Data without AI (sync, database, website) | Built and verified. No logged decision used the website views. Its database fed the one logged use. | docs/sync_tests.md, docs/app_verification.md, docs/usage_log.md:8 |
| C1. LLM chatbot | Not built (`SHOW_ASSISTANT = False`). The one real use was Claude acting as a front end to my database, outside this repo, not evaluated. | app/streamlit_app.py:61, docs/usage_log.md:8 |
| C2. Agent | Not built. The agent role is commented out. | db/roles.sql:36-45 |

The value came from Option B, the data. Grounding matters: with no data attached, Gemini answered 0 of 3 answer-type golden questions correctly and suggested PDUs that are not on my approved list. <!-- src: evals/ungrounded_baseline.md:57, 107, 124, 162 --> My one real use went through an LLM front end. One use does not prove a chatbot is needed.

## Measured results

| Check | Result |
|---|---|
| Scheduled syncs, Nov 16 to 21 | 10 of 10 success, 64 new parts <!-- src: docs/sync_tests.md:124, 141 --> |
| Golden reference queries, Nov 21 | 13 of 13 returned rows, 5 decline questions skipped by design <!-- src: docs/sync_tests.md:122-123 --> |
| Site vs database, PDUs, Dec 4 | "110 of 147 in-stock power strips state no amp rating": match <!-- src: docs/app_verification.md:19, 29 --> |
| Site vs database, 23 in racks, Dec 4 | 6 L-Com racks, 0 in stock, 80 days: match <!-- src: docs/app_verification.md:33, 45 --> |
| Site vs database, Ethernet, Dec 4 | 3 of 6 values differed. A sync between readings sold out one part. <!-- src: docs/app_verification.md:12, 83, 98 --> |
| Read-only access, Dec 4 | SELECT works, INSERT and DELETE denied <!-- src: docs/app_verification.md:144-149 --> |
| Chatbot accuracy, agent task success | Not measured (not built, no docs/eval_report.md) |

**Against the value hypothesis:**
- Wrong-part orders: baseline 3 of 6, target 0. <!-- src: docs/implementation_brief.md:30 --> Measured: Not measured. The usage log has no "correct on arrival" column, though the brief planned one. <!-- src: docs/implementation_brief.md:33; docs/usage_log.md:6 -->
- Time to a budgetary number: baseline about 2 days, target under 15 minutes. <!-- src: docs/implementation_brief.md:31 --> Measured: one use under 1 minute for the PDU, whip and specs. The log does not record a price. <!-- src: docs/usage_log.md:8 -->

**Data gaps.** 110 of 147 in-stock power strips state no amp rating. <!-- src: docs/app_verification.md:19 --> On Nov 16 the data held no Vertiv parts. <!-- src: docs/data_quality.md:202-203 --> I have not confirmed whether the Vertiv PDU in the Nov 25 use came from my database or from Claude's own knowledge.

## Measured cost

| Item | Measured | Brief estimate | Gap explained |
|---|---|---|---|
| Per chatbot question | Not measured (not built) | $0.0011 <!-- src: docs/implementation_brief.md:42; derived: 8,000 x $0.10/M + 600 x $0.50/M --> | No chatbot |
| Per agent run | Not measured (not built) | None | No agent |
| Monthly at my usage | $0: Render, Supabase and Actions on free plans <!-- src: render.yaml:8; confirmed 12/11 --> · Claude front end not measured | $0.33 for the LLM <!-- src: docs/implementation_brief.md:42 --> | No LLM deployed |
| Monthly at 100 users | Not measured | None | One sync serves every reader, so only an LLM would scale with users (inference). Mouser terms block this without consent. |
| Hosting | $0: all free plans <!-- src: render.yaml:8; confirmed 12/11 --> | $0 on free tiers <!-- src: docs/implementation_brief.md:40 --> | Matches |
| Mouser API calls | 198 per sync, about 400 a day of 1,000 <!-- src: docs/sync_tests.md:40; README.md:190-191 --> | 34 per sync, 68 a day <!-- src: docs/implementation_brief.md:41 --> | About 6 times the estimate. The brief used the first fetch's 34 calls. The sync also re-checks every known part. One failed run burned 250 calls for no data. <!-- src: docs/data_quality.md:5; README.md:166-167; docs/sync_tests.md:93 --> |
| My time | At least 12 hours, not tracked | Not estimated | I did not log hours. This is my estimate. |

## Risks and monitoring

**Permissions.** No 7.3 matrix is in the repo, so this shows what is enforced today.

| Action | Who can | Enforced by | Evidence |
|---|---|---|---|
| Read parts and sync history | Website, status script, golden checker | `app_reader` SELECT grant plus a read-only connection | db/roles.sql:19-34, app/streamlit_app.py:71 |
| Change or delete parts data | Sync job only (owner role) | Owner credential never on Render | README.md:61, 88-91 |
| Call the Mouser API | Sync job only | Key in `.env` and an Actions secret | README.md:65, .github/workflows/sync.yml:27-32 |
| Create or approve proposals | Nobody (agent not built) | Agent role not created | db/roles.sql:36-45 |
| Claude front end, Nov 25 | Role not recorded | Not confirmed | docs/usage_log.md:8 |

**Red team.** Not done. No chatbot or agent exists to attack.

**Who could be harmed at scale.** Buyers who filter on 20 A and order a lookalike. Projects delayed by a wrong rack. Buyers who rank on listed price: 446 of 1,639 parts carry a tariff the price excludes. <!-- src: docs/data_quality.md:180 --> The Mouser relationship: their terms restrict storing their data in my own database. <!-- src: docs/data_dictionary.md:161-163 -->

| Metric | Threshold | Who gets alerted today |
|---|---|---|
| Hours since last successful sync | 13 <!-- src: scripts/status.py:19; render.yaml:15-16 --> | Site visitors (banner). Me, by GitHub Actions failure email <!-- src: docs/data_quality.md:241-243 --> |
| Failed sync run | Any | Me, by GitHub email |
| Partial or missed run | Any | Nobody <!-- src: docs/data_quality.md:244-248 --> |
| Mouser calls per run | Proposed: 250-call cap reached <!-- src: README.md:170 --> | Proposed: me |

**Open issue, fixed Dec 11.** From Nov 22 every scheduled run failed at "Freshness check" while "Sync" succeeded. The cause: the GitHub Actions secret `APP_DATABASE_URL` held a pasted command line instead of the database URL. The log said `missing "=" after "notepad"`. I made the same mistake on Render earlier and fixed it there, but the GitHub copy is separate. I replaced the secret on Dec 11. GitHub also ran the twice-daily schedule about once a day, so the site showed a stale warning. An alert that fires every run gets ignored. <!-- src: Actions run #44 log; .github/workflows/sync.yml:33-37 -->

## Adoption plan

**Who else.** The datacenter managers on my team and another senior datacenter architect. They pick the same PDUs, racks and cables.

**What they need to trust it.** Exact specs checked against a standard, such as 20 A circuits, and a tool that never orders for them. <!-- src: docs/baseline_log.md:21-22 --> The site already shows data age.

**First-time test.** None recorded (no docs/user_test.md). Onur Akyol's code review is the closest evidence: he found setup messages shown to visitors and a "no rating" count that mixed in out-of-stock strips. Both were fixed. <!-- src: docs/peer_review.md:34-35 -->

**Rollout.**
1. Fix the freshness alert. Get Mouser's written consent for workplace use. <!-- src: docs/implementation_brief.md:53 -->
2. One teammate uses the read-only views for 30 days and logs each decision with a timer (proposed).
3. Then build a read-only chatbot and score it on the 18 golden questions. <!-- src: evals/golden_questions.csv -->
4. Agent last, with mandatory human approval, or not at all.

## Measured verdict

| | Baseline log | Usage log |
|---|---|---|
| Entries | 6, all reconstructed or estimated <!-- src: docs/implementation_brief.md:8 --> | 1 real use, Nov 25 <!-- src: docs/usage_log.md:8 --> |
| Time per decision | 5 to about 120 minutes hands-on, plus days of calendar time. Median Not measured (not timed) <!-- src: docs/baseline_log.md:11-16 --> | Under 1 minute |
| Median confidence | 5 (values 5, 5, 4, 5, 5, 2) <!-- src: docs/baseline_log.md:11-16; median computed --> | 5 |
| What I used | Google and vendor email | Claude as a front end to the database, not the site views |

Confidence did not predict correctness in the baseline, so an unchanged 5 says little. What I wished for: an alternative part when the first is unavailable. <!-- src: docs/usage_log.md:8, 12 -->

In my words: it is not going to change my decisions, but I will keep using it after the course. It just makes it faster.

## Scorecard, final version

No 7.3 scorecard is in the repo, so this compares 4.3 with now.

| Factor | 4.3 | Now | Evidence for change |
|---|---|---|---|
| Real user and workflow | Yellow | Yellow | Still only me, one logged use |
| Data access | Green | Yellow | About 400 of 1,000 calls a day, not 68. Office use needs Mouser consent. <!-- src: README.md:190-191; docs/implementation_brief.md:41, 53 --> |
| Data understanding | Red | Yellow | Gaps measured and shown on the site <!-- src: docs/app_verification.md:19, 102-108 --> |
| Freshness and monitoring | Yellow | Yellow | Automated twice a day, but partial and missed runs alert nobody <!-- src: .github/workflows/sync.yml:5; docs/data_quality.md:244-248 --> |
| Grounding | Red | Red | Chatbot not built. Nov 25 answer not traced to the database. |
| Bounded autonomy | Green | Green | Read-only role and connection verified Dec 4. No agent. <!-- src: docs/app_verification.md:140-151 --> |
| Evaluation | Green | Yellow | Data checks pass. No chatbot or agent evaluation. |
| Measured value and cost | Yellow | Red | One logged use, untimed baseline, no LLM cost |
| Adoption | Yellow | Red | No user test. License unresolved. |
| Governance and accountability | Green | Yellow | One owner, no backup. <!-- src: docs/data_quality.md:237 --> Storage terms unresolved. |

Biggest change: the data layer is stronger than I rated it, and the AI layers are weaker because they do not exist yet.

## Recommendation

**Keep piloting the data layer. Do not fund the chatbot or agent. Do not deploy to other buyers yet.**

Move to deploy when:
- The freshness check passes on scheduled runs after the Dec 11 secret fix, and partial runs alert someone.
- At least 10 timed real decisions are logged with "correct on arrival" (proposed).
- Mouser gives written consent for workplace use.

Fund a chatbot only after a read-only version is scored on the golden questions with cost per question measured. Drop the agent. Stop the pilot if 30 days pass with no new real uses (proposed).

AI use: Portions of this document were drafted with Claude and revised by Anthony Huie; every number was checked against the repository files listed above.
