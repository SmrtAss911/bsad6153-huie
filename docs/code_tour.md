# Code Tour: Milestone 4 website

AIAS 3: drafted by Claude from the code on branch `milestone-4`. Every line number below is a claim for me to check.
Mark the **Check** column with ✓ (correct) or ✗ (wrong) after opening the file at that line.

The `app/` folder has one source file, `app/streamlit_app.py`. (`app/__pycache__/` is Python's compiled cache and Git ignores it.)

## app/streamlit_app.py

**What it does:** the public Streamlit site "Datacenter Parts Lookup". It shows a freshness banner from `sync_runs`,
then three tabs that answer the app spec's three questions: PDUs by stated rating (Q1/Q2), racks by stated width (Q3),
and cables in stock with their ETA (Q4). Each tab has filters, and every filter value goes into the SQL as a `%s` parameter.
Each query function is cached for 15 minutes (`st.cache_data(ttl=900)`). The page is drawn in `main()`, which runs only
when Streamlit runs the file, so the query functions can be imported for testing. The sign-in and Assistant section
are kept for Milestone 5.

### (a) Where the database connection is opened

| Line | What happens | Check |
|---|---|---|
| 55–57 | `_connect()` is the only `psycopg.connect(...)` call. It uses `APP_DATABASE_URL` (the read-only `app_reader` role) with `connect_timeout=10`. | |
| 62 | `_fetch_df()` opens a connection with `with _connect() as conn:`. All view queries go through it. | |
| 80 | `_query_latest_successful_sync()` opens its own connection with `with _connect() as conn:`. | |

### (b) Where each query runs

| Line | Function | SQL / question | Parameters | Check |
|---|---|---|---|---|
| 63 | `_fetch_df` | Runs every view query: `conn.execute(sql, params)` | passed in by the functions below | |
| 82 | `_query_latest_successful_sync` | `max(finished_at)` from `sync_runs` | `status = %s` ('success') | |
| 91 | `query_pdu_ratings` | Distinct stated amp ratings, for the filter's choices | `category` | |
| 107 | `query_pdu_rating_summary` | Q2: power strips per stated rating, including "not stated" | `category` | |
| 127 | `query_pdus` | Q1: power strips stating the chosen rating | `category`, `rated_amps`, `in_stock_only`, search text and pattern ×2, `MAX_ROWS` | |
| 149 | `query_racks` | Q3: racks by stated width | `category`, `show_all_widths`, `width_in`, search text and pattern ×2, `MAX_ROWS` | |
| 169 | `query_cable_summary` | Q4: per-category stock, ETA and lead-time counts | `categories` (one array parameter) | |
| 200 | `query_cables` | Q4 detail: one category's cables with their next ETA | `category`, `stock_status` ×3, search text and pattern ×2, `MAX_ROWS` | |

The views call these query functions through `load()` (line 268) at lines 342, 366, 382 (PDUs), 405 (racks), and 424, 461 (cables).
Each query function has `@st.cache_data(ttl=CACHE_TTL_SECONDS)` (900) on the line above its `def`: lines 76, 88, 104, 123, 145, 166 and 196.
No query selects `parts.raw`.

### (c) Where secrets and settings are read

| Line | What is read | Check |
|---|---|---|
| 27 | `load_dotenv()` loads `.env` locally (on Render, values come from the service's environment). | |
| 30 | `FRESHNESS_HOURS` (not secret), default `"13"`. | |
| 57 | `os.environ["APP_DATABASE_URL"]`: the only place the connection string is used. | |
| 232 | `os.environ.get("APP_DATABASE_URL")`: checks only that it is set, for the freshness banner. | |
| 264 | `os.environ.get("APP_DATABASE_URL")`: checks only that it is set, before each view query. | |
| 489 | `os.environ.get("APP_PASSWORD", "")`: the sign-in password (Milestone 5). | |

`DATABASE_URL` (the owner role) is not read anywhere in this file.

### (d) Where errors are handled

| Line | What is handled | What the visitor sees | Check |
|---|---|---|---|
| 232–233 | `APP_DATABASE_URL` not set (banner) | "Database not connected yet…" (line 246) | |
| 236 | `psycopg.errors.UndefinedTable` (no `sync_runs` table) | "No sync history yet…" (line 248) | |
| 238 | Any other `psycopg.Error` in the sync query | `UNAVAILABLE_MESSAGE` (line 250), no exception text | |
| 251–252 | No successful sync ever | "The data has never been synced successfully." | |
| 256–257 | Data older than `FRESHNESS_HOURS` | "This data may be out of date…" | |
| 264–265 | `APP_DATABASE_URL` not set (views) | "Database not connected yet." | |
| 269–271 | Any `psycopg.Error` in a view query | `UNAVAILABLE_MESSAGE`, no exception text | |
| 292–293 | Empty detail result | "No parts match." | |
| 426–427 | Empty cable summary | "No parts match." | |
| 497–501 | Wrong sign-in password (constant-time compare) | "That password is incorrect." | |

The messages are defined once at lines 47–48. Streamlit caches only successful results, so a database error is not kept for the 15-minute TTL.
