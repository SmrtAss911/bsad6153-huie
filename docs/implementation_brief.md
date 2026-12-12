# Implementation Brief: Datacenter Parts Sourcing
Anthony Huie · BSAD 6153 · 4.3 · November 2026

## My workflow
I decide which datacenter parts to buy (part number, spec and vendor) for each item on a pick list, based on spec, stock, lead time and price. I make this decision anywhere from several times a day to once a week, depending on workload.

Today it is manual: email the vendor for a quote, wait about half a day, reply "yes, order," wait another half day. My baseline log (`docs/baseline_log.md`) has 6 entries, all reconstructed or estimated; timed measurement starts with the Milestone 4 usage log.

| Decision | Hands on time | Outcome |
|---|---|---|
| APC cabinets | about 120 min, a week or more calendar | Wrong rack type received (network instead of server) |
| Vertiv PDUs | about 120 min | Ten 16 A units received instead of 20 A |
| Racks, Illinois site | unknown; one month wait plus rework | 23 inch racks instead of 19 inch |
| Commodity cables | 5 to 10 min; a couple of days calendar | Correct but slow |
| SFP optics | about 15 min so far | Waiting on a quote from a generic description |
| Cable management | 2 to 3 weeks on and off | On hold, no standards |

In 3 of 6 decisions the wrong part was ordered, and my confidence was 4 or 5 out of 5 on all three. Confidence did not predict correctness. My main frustrations: the research takes too long by hand, AI answers are generic and miss installation nuances, and vendor titles look the same while the specs differ.

## Should this use AI?
| Option | Solves | Costs | Could go wrong |
|---|---|---|---|
| **A. No new technology:** approved model list (20 A PDUs, 19 inch racks) and preferred vendor checklist | Wrong spec orders, my most expensive mistakes | A few hours; $0 | Stock, price and lead time still checked by hand; list goes stale |
| **B. Data without AI:** scheduled Mouser sync into Supabase plus saved SQL reports (in stock, lowest price, long lead time, missing amps or rack width) | Lookup and comparison work; exact answers (Q1 already lists 18 in stock 20 A strips) | $0 on free tiers | Only as fresh as the last sync; a Mouser format change can load silently wrong values; personal use terms |
| **C. LLM chatbot (M5) and agent (M6)** that drafts a recommended order for my approval | Loosely worded requests matched to real parts; drafting the recommendation | LLM usage; more testing | Picks a part that only looks equivalent (my 16 A vs 20 A mistake), invents a part number, sounds too certain |

**Conclusion.** Most of the value is in A plus B: fixed standards and exact database answers. The LLM only helps match plain language specs to commodity parts and draft a recommendation. I should be choosing the rack model and PDU to get it accurate, but have the data that the database has to support it.

## Value hypothesis
1. **Wrong part orders:** baseline 3 of 6 logged decisions. Target: 0 wrong spec orders on decisions made with the tool.
2. **Time to a budgetary number:** baseline about 2 days of calendar time for an emailed commodity quote. Target: a budgetary number in under 15 minutes.

Measurement: from Milestone 4, every real sourcing decision goes in `docs/usage_log.md` with a timer, the tool used, whether I still checked the vendor, and whether the part was correct on arrival.

## Early cost estimate
Prices checked 2026-11-13.

| Item | Assumption | Per month |
|---|---|---|
| Supabase, GitHub Actions, Render | Free tiers (500 MB database; public repo; 750 instance hours, sleeps when idle) | $0 |
| Mouser Search API | 1,000 calls per day; 2 syncs of 34 calls use 68 (6.8%) | $0 |
| LLM: Claude Haiku 5.5 | $0.10 in and $0.50 out per million tokens; 8,000 tokens in, 600 out per question | $0.33 at 10 questions a day (Sonnet 5.5 would be $6.60) |

**Spending cap:** a $5 monthly spend limit set in the Claude Console. At the limit the API refuses requests; the chatbot shows "Assistant unavailable, use the saved reports," and the Option B reports keep working.

## Risks and governance
A wrong answer could mean the wrong part, overpaying (tariffs not in the listed price apply to 407 of 1,456 parts), or a missed lead time that delays a job. Public site visitors could be misled by a stale price, so every page shows the last sync time and says to confirm on Mouser. The data is about parts, not people; no employer, customer or patient data goes in. The AI must never place an order, send a quote request or email, or write to the data tables; it reads through the read only `app_reader` role and drafts a recommendation I approve.

## Scorecard self assessment (version 1)
| Factor | Rating | Why |
|---|---|---|
| Real user and workflow | Yellow | It's just me using it so far, but I don't believe the data is as complete as I need it to be to become a green. |
| Data access | Green | A thousand calls a day is just fine for me personally, and with it storing in my personal database, I don't really need to change a lot. If I ever did take it to the office, which I'm planning on doing, I'll have to get the office to pay for a commercial license. |
| Data understanding | Red | Because none of the racks said 19, I had to go back and do additional research as to why. That caused additional manual labor, but also confusion and distrust of the data. |
| Freshness and monitoring | Yellow | I have to manually run it, but at least it's human in the loop and I have to manually force it to run. |
| Grounding | Red | It's not built yet. |
| Bounded autonomy | Green | It's read only, and therefore people can't screw it up. |
| Evaluation | Green | I have the golden questions. |
| Measured value and cost | Yellow | I just need to put some statistics or quantification to that. |
| Adoption | Yellow | I don't know if I can get a license. |
| Governance and accountability | Green | No patient data goes into it, and right now it's under my control, so no one else can screw it up. |

**Two weakest factors and plans**
- **Data understanding:** I want to either find additional sources of data or a way to interpret the description that's there to get the data. For example, it's 750 millimeters wide, therefore it can't be a 23 inch rack, therefore it is a 19 inch rack. And put it in a way that can give better confidence in the data.
- **Grounding:** Build it in Milestone 5 and test it against my golden questions and my own experience.

*AI use: parts of this brief were drafted with Claude (Anthropic) from my baseline log and repo and checked against provider pricing pages. Scorecard ratings, reasons, plans, targets and the conclusion are mine.*

**Sources (checked 2026-11-13):** [Anthropic pricing](https://platform.claude.com/docs/en/about-claude/pricing) · [Anthropic spend limits](https://platform.claude.com/docs/en/api/rate-limits) · [Supabase pricing](https://supabase.com/pricing) · [Render free tier](https://render.com/docs/free) · [Mouser Search API](https://www.mouser.com/api-search/)

---

## 7.3 Governance and user test review (December 11, 2026)

**What exists today:** the data layer only. Mouser API → scheduled sync (GitHub Actions) → Supabase Postgres → read-only `app_reader` role → public Streamlit site on Render. The Milestone 5 chatbot and Milestone 6 agent were not built, so there is no LLM, no proposals table and no sign-in.

### A. Permissions matrix
| Action | Automatic / Needs human approval / Never | Enforced by | Evidence |
|---|---|---|---|
| Read parts data and sync history | Automatic (website, status script, golden checker) | Database: `app_reader` has SELECT only; the app opens a read-only connection | db/roles.sql; `_connect()` in app/streamlit_app.py; docs/app_verification.md (SELECT works, INSERT and DELETE denied, Dec 4) |
| Insert, change or delete parts data | Never for the website; scheduled sync job only | Database: only the owner role can write; the owner credential is never on Render | db/roles.sql; README deploy notes (only APP_DATABASE_URL on Render) |
| Call the Mouser API | Scheduled or manual sync only | Code: key stays server side (`.env`, GitHub secret); 250-call cap per run | ingest/sync.py `MAX_CALLS`; .github/workflows/sync.yml |
| Place an order, send a quote request or email | Never | Not built; no code path exists | Repository has no ordering or email code |
| Create or approve proposals | Not applicable (agent not built) | Agent role commented out | db/roles.sql (Week 6 block commented) |
| Use a chatbot | Not applicable (chatbot not built) | `SHOW_ASSISTANT = False` | app/streamlit_app.py |
| Show information about real people | Never | Data model holds parts only | db/schema.sql (no person tables) |
| Spend money | Never; every service is on a free plan | No paid plan or LLM key in production | render.yaml (free plan); Supabase and Actions free plans |

**Prompt-only rules:** none today. There is no LLM in production, so every rule above is enforced by a database grant or by code that does not exist. When a chatbot is added, its decline rules must be checked in code, not only in the prompt.

**Highest-harm action:** a write or delete against the parts data, which would show buyers wrong specs or stock. What stops it: the website can only connect as `app_reader` with SELECT, over a read-only connection, and the owner credential lives only in my `.env` and a GitHub Actions secret. How I know: the Dec 4 read-only test, where INSERT and DELETE were denied (docs/app_verification.md).

**Second risk, found and fixed Dec 11:** scheduled runs failed the Freshness check from Nov 22 because the GitHub Actions secret `APP_DATABASE_URL` held a pasted command instead of the database URL. Sync kept working, but the site showed a stale warning. Replaced the secret on Dec 11. Manual runs #46 and #47 that evening passed both the Sync and Freshness check steps.

**Signed-out visitor:** the site has no sign-in. Anyone can open the three read-only views (PDUs, racks, cables), see the freshness banner and follow "View on Mouser" links. They cannot change anything.

### B. Usage log analysis (my words; counts copied from docs/usage_log.md and docs/baseline_log.md)
| | Baseline log | Usage log |
|---|---|---|
| Real uses | 6 entries, reconstructed | 1 (Nov 25) |
| Time per decision | Minutes to hours hands-on, plus days waiting on vendor quotes | Under 1 minute |
| Confidence | Mostly 5 (values 5, 5, 4, 5, 5, 2) | 5 |
| What I used | Google and vendor email | Claude as a front end to my database |

In my words: "The only moment I didn't trust the answer is when some of the wording that came over automatically from the lookups, stuff that I didn't put in, that Mouser or the sources put in, just wasn't clear enough, and so I had to do an additional validation to make sure, and that additional validation then made it right in my mind. The wording was fine, it was factually correct. It was just a little ambiguous. So I wanted to independently search, which I did, and it came out fine."

Times it was wrong: none found.

### C. First-time user test
Not completed. My partner was **Onur Akyol**. We agreed on Tuesday evening (Dec 8), but my work travel got in the way and the session did not happen. I asked again on Dec 11 by Canvas message and email. See docs/user_test.md.

### D. Scorecard version 2
| Factor | 4.3 | Now | Evidence for change |
|---|---|---|---|
| Real user and workflow | Yellow | Yellow | Still only me, one logged use |
| Data access | Green | Yellow | About 400 of 1,000 Mouser calls a day, not the 68 I estimated. Office use needs Mouser's consent |
| Data understanding | Red | Yellow | Gaps measured and shown on the site (110 of 147 in-stock power strips state no amp rating) |
| Freshness and monitoring | Yellow | Yellow | Automated twice a day; a bad secret made the check fail Nov 22 to Dec 11; fixed Dec 11, runs #46 and #47 green |
| Grounding | Red | Red | Chatbot not built |
| Bounded autonomy | Green | Green | Read-only role and connection verified Dec 4; no agent |
| Evaluation | Green | Yellow | Data checks pass; no chatbot or agent evaluation |
| Measured value and cost | Yellow | Red | One logged use; baseline not timed |
| Adoption | Yellow | Red | No user test; license unresolved |
| Governance and accountability | Green | Yellow | One owner, no backup; Mouser storage terms unresolved |

**Most worried about:** measured value and adoption. One logged use and no user test is not enough evidence to offer this to other buyers.

### E. Revised value hypothesis (my words)
The target (no wrong-part orders, a budgetary number in under 15 minutes): "It's definitely realistic. I wouldn't say too modest or wrong."

Where the value comes from: "The value is definitely in the speed and accuracy."

*AI use (7.3): Parts A and D were drafted with Claude from my repository and checked against it. Parts B, C and E are my own words.*
