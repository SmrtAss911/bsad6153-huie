# App Spec: Datacenter Parts Lookup (Milestone 4)

Written before any app code. AIAS 3: drafted with Claude from my baseline log, queries and golden questions; the questions and rules are mine.

## Who it's for
- **Me first.** I pick datacenter parts (PDUs, racks, cables) for pick lists. The site replaces the Google search and vendor email round trip for the lookup step.
- **A public visitor** should understand: this is Mouser catalog data, how fresh it is, and that it's a student project, not a store or a recommendation.

## The 3 questions it must answer
Each comes from a wrong part or a slow lookup in my baseline log, and from `db/queries.sql`.
1. **Which in-stock PDUs state 20 A, and how many state no rating?** (Q1/Q2, GQ01/GQ02; the Vertiv 16 A vs 20 A mix-up.) Show the strips that state the selected rating, and the count that state none, so a filter on amps alone never hides them.
2. **Which racks state a 19" or 23" width, and which state none?** (Q3, GQ03; the Illinois 23" racks.) Racks with no stated width are flagged "check datasheet." Never assume they are 19".
3. **Which cables are in stock, and do the out-of-stock ones have an ETA?** (Q4; commodity cables.) Lead time 0 shows as "not stated", not "0 days".

## How it connects
- Only as `app_reader`, via `APP_DATABASE_URL`. Read-only. It never writes.
- Every user value (category, rating, width, search text) goes in as a query parameter, never pasted into SQL.
- Results cached with `st.cache_data`, TTL 15 minutes. The sync runs every 12 hours, so 15 minutes never hides a new sync for long, and it keeps the free Supabase database from being queried on every click.

## Freshness
- Banner at the top from `sync_runs`: last successful sync, and how old it is.
- Warning when older than **13 hours**: my Milestone 3 guarantee (12-hour schedule plus 1 hour for GitHub delays). `FRESHNESS_HOURS=13`.
- Each table shows `data_as_of`, so stock and price read as "as of," not live.

## What it must never do
- Show secrets, connection strings, or raw error traces. Errors and empty results show a plain message.
- Write to the database.
- Show `parts.raw` (the full API response) or bulk-export the data. Mouser's terms restrict storing and redistributing their content.
- Show Mouser data without attribution. Every view credits Mouser Electronics and links each part to its Mouser product page.
- Present the data as a recommendation or a price quote. Stated ratings are the unit's rating, often its input, not per-circuit.

## Done looks like
- Freshness banner with a stale warning at 13 hours.
- Three views (PDUs, racks, cables), each answering one question above.
- At least one interactive filter that changes the query through a parameter.
- Friendly failure for no data, no connection, and database errors.
- About section: Mouser data with attribution, 12-hour sync, student project for BSAD 6153, free Render tier sleeps and takes about a minute to wake.
- Runs locally and on Render with the same code; only `APP_DATABASE_URL` set on Render, never `DATABASE_URL`.
