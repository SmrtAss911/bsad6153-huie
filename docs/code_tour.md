# Code Tour: Milestone 4 website

AIAS 3: drafted by Claude from the code on branch `milestone-4` at commit `f2484fc` (11-29-2026). Every line number is a claim to check.

**Check result (12-04-2026, against `dddd1e4`, the commit live on Render):** the tour was right for `f2484fc`, but my later
commits moved almost every line. `394ef72` added the read-only connection and visitor messages from Onur's review,
and `dddd1e4` added URL stripping and error logging. So nearly every line number below is ✘. The correct line is
in the **Check** column, and claims whose *content* changed say so. Lesson: a code tour goes stale the moment the
code changes, so check it against the commit you deploy, not the one it was written for.

The `app/` folder has one source file, `app/streamlit_app.py`. (`app/__pycache__/` is Python's compiled cache and Git ignores it.)

## app/streamlit_app.py

**What it does:** the public Streamlit site "Datacenter Parts Lookup". It shows a freshness banner from `sync_runs`,
then three tabs that answer the app spec's three questions: PDUs by stated rating (Q1/Q2), racks by stated width (Q3),
and cables in stock with their ETA (Q4). Each tab has filters, and every filter value goes into the SQL as a `%s` parameter.
Each query function is cached for 15 minutes (`st.cache_data(ttl=900)`). The page is drawn in `main()`, which runs only
when Streamlit runs the file, so the query functions can be imported for testing. The sign-in and Assistant section
are kept for Milestone 5 (hidden: `SHOW_ASSISTANT = False`).

### (a) Where the database connection is opened

| Line (AI claim) | What happens | Check |
|---|---|---|
| 55–57 | `_connect()` is the only `psycopg.connect(...)` call. It uses `APP_DATABASE_URL` (the read-only `app_reader` role) with `connect_timeout=10`. | ✘ now **68–72**. Content changed too: the URL is `.strip()`ped (line 70) and `conn.read_only = True` (line 71) makes every transaction read-only on top of the role's grants. |
| 62 | `_fetch_df()` opens a connection with `with _connect() as conn:`. All view queries go through it. | ✘ now **88** |
| 80 | `_query_latest_successful_sync()` opens its own connection with `with _connect() as conn:`. | ✘ now **106** |

### (b) Where each query runs

| Line (AI claim) | Function | SQL / question | Parameters | Check |
|---|---|---|---|---|
| 63 | `_fetch_df` | Runs every view query: `conn.execute(sql, params)` | passed in by the functions below | ✘ now **89** |
| 82 | `_query_latest_successful_sync` | `max(finished_at)` from `sync_runs` | `status = %s` ('success') | ✘ now **108** |
| 91 | `query_pdu_ratings` | Distinct stated amp ratings, for the filter's choices | `category` | ✘ now **117** |
| 107 | `query_pdu_rating_summary` | Q2: power strips per stated rating, including "not stated" | `category` | ✘ now **133** |
| 127 | `query_pdus` | Q1: power strips stating the chosen rating | `category`, `rated_amps`, `in_stock_only`, search text and pattern ×2, `MAX_ROWS` | ✘ now **153** |
| 149 | `query_racks` | Q3: racks by stated width | `category`, `show_all_widths`, `width_in`, search text and pattern ×2, `MAX_ROWS` | ✘ now **175** |
| 169 | `query_cable_summary` | Q4: per-category stock, ETA and lead-time counts | `categories` (one array parameter) | ✘ now **195** |
| 200 | `query_cables` | Q4 detail: one category's cables with their next ETA | `category`, `stock_status` ×3, search text and pattern ×2, `MAX_ROWS` | ✘ now **226** |

AI claim: the views call these through `load()` (line 268) at lines 342, 366, 382, 405, 424, 461.
Check: ✘ now `load()` runs the query at **298** (defined at 292), called at **373, 397, 413** (PDUs), **436** (racks), **455, 492** (cables).

AI claim: `@st.cache_data(ttl=CACHE_TTL_SECONDS)` at lines 76, 88, 104, 123, 145, 166, 196.
Check: ✘ now **102, 114, 130, 149, 171, 192, 222**.

AI claim: no query selects `parts.raw`. Check: ✔ (only the docstring at line 10 mentions it).

### (c) Where secrets and settings are read

| Line (AI claim) | What is read | Check |
|---|---|---|
| 27 | `load_dotenv()` loads `.env` locally (on Render, values come from the service's environment). | ✘ now **31** |
| 30 | `FRESHNESS_HOURS` (not secret), default `"13"`. | ✘ now **39** |
| 57 | `os.environ["APP_DATABASE_URL"]`: the only place the connection string is used. | ✘ now **70**, and no longer the only place: `_log_db_error()` reads it at **77** to mask the password out of logged errors. |
| 232 | `os.environ.get("APP_DATABASE_URL")`: checks only that it is set, for the freshness banner. | ✘ now **258** |
| 264 | `os.environ.get("APP_DATABASE_URL")`: checks only that it is set, before each view query. | ✘ now **294** |
| 489 | `os.environ.get("APP_PASSWORD", "")`: the sign-in password (Milestone 5). | ✘ now **520** |

AI claim: `DATABASE_URL` (the owner role) is not read anywhere in this file. Check: ✔

### (d) Where errors are handled

| Line (AI claim) | What is handled | What the visitor sees | Check |
|---|---|---|---|
| 232–233 | `APP_DATABASE_URL` not set (banner) | "Database not connected yet…" (line 246) | ✘ now **258–259**, shown at **275**. Content changed: visitors see "Data is not available right now."; the setup hint goes to the server log (274). |
| 236 | `psycopg.errors.UndefinedTable` (no `sync_runs` table) | "No sync history yet…" (line 248) | ✘ now **262**, shown at **278** as "Data is not available right now."; hint logged at 277. |
| 238 | Any other `psycopg.Error` in the sync query | `UNAVAILABLE_MESSAGE` (line 250), no exception text | ✘ now **265**, shown at **280**. New: the error is logged with the password masked (`_log_db_error`, 75–83). |
| 251–252 | No successful sync ever | "The data has never been synced successfully." | ✘ now **281–282** |
| 256–257 | Data older than `FRESHNESS_HOURS` | "This data may be out of date…" | ✘ now **286–287** |
| 264–265 | `APP_DATABASE_URL` not set (views) | "Database not connected yet." | ✘ now **294–295**, and the text is now "Data is not available right now." |
| 269–271 | Any `psycopg.Error` in a view query | `UNAVAILABLE_MESSAGE`, no exception text | ✘ now **299–303** (also logged, masked) |
| 292–293 | Empty detail result | "No parts match." | ✘ now **323–324** |
| 426–427 | Empty cable summary | "No parts match." | ✘ now **457–458** |
| 497–501 | Wrong sign-in password (constant-time compare) | "That password is incorrect." | ✘ now **528–532** |

AI claim: the messages are defined once at lines 47–48. Check: ✘ now **56–58** (a third, `NOT_AVAILABLE_MESSAGE`, was added).
AI claim: Streamlit caches only successful results, so a database error is not kept for the 15-minute TTL. Check: ✔ (errors are raised inside the cached function and caught in `load()`).
