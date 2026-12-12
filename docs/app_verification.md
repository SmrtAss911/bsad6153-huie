# App verification

Note: AIAS 3: SQL and write-up drafted by Claude Code; numbers checked by me against the live site.

- **Site:** https://bsad6153-project-hp0v.onrender.com, commit `dddd1e4`, read 2026-12-04 about 1:50 PM CT (19:50 UTC). Its banner said "Data last updated 2026-12-04 11:49 UTC".
- **Database:** every query ran as `app_reader`. Checks 1 to 3 ran 2026-12-04 20:11 UTC (2:11 PM CT).

| Check | Result |
|---|---|
| 1. In-stock power strips with no amp rating | Match |
| 2. 23" racks | Match |
| 3. Ethernet cable summary row | Mismatch on 3 of 6 values: a sync ran between the site reading and the query |
| Read-only access | SELECT works, INSERT and DELETE denied |

## Check three numbers

### 1. PDUs: in-stock power strips with no amp rating

**Site:** "110 of 147 in-stock power strips state no amp rating".

```sql
select count(*) as in_stock_power_strips,
       count(*) filter (where rated_amps is null) as no_amp_rating
from parts
where category = 'Power Outlet Strips'
  and in_stock_qty > 0;
```

**Result (20:11 UTC):** 147 in stock, 110 with no amp rating. **Match.**

### 2. Racks: the "23 in" filter

**Site:** 6 racks, all L-Com, 0 in stock, 80 days lead time, data as of 2026-11-17 20:08 UTC.

```sql
select m.name as manufacturer, p.mouser_part_number, p.in_stock_qty, p.lead_time_days,
       p.data_as_of at time zone 'UTC' as data_as_of_utc
from parts p
join manufacturers m on m.manufacturer_id = p.manufacturer_id
where p.category = 'Racks & Rack Cabinets'
  and p.rack_width_in = 23
order by p.mouser_part_number;
```

**Result (20:11 UTC):** 6 rows, all L-Com, all 0 in stock, 80 days, data as of 2026-11-17 20:08 UTC. **Match.**

### 3. Cables: the "Ethernet Cables / Networking Cables" row

```sql
-- Counts
select count(*) as parts,
       count(*) filter (where in_stock_qty > 0) as in_stock,
       count(*) filter (where in_stock_qty = 0) as out_of_stock
from parts
where category = 'Ethernet Cables / Networking Cables';

-- Out-of-stock parts with a shipment on the way
select count(distinct p.part_id) as out_of_stock_with_eta,
       min(o.expected_date) as soonest_eta
from parts p
join part_on_order o on o.part_id = p.part_id
where p.category = 'Ethernet Cables / Networking Cables'
  and p.in_stock_qty = 0
  and o.expected_date >= current_date;

-- Lead time (0 means Mouser stated none)
select round(avg(lead_time_days) filter (where in_stock_qty = 0), 1) as avg_out_of_stock_parts,
       round(avg(lead_time_days), 1) as avg_all_parts
from parts
where category = 'Ethernet Cables / Networking Cables'
  and lead_time_days > 0;
```

| Value | Site (19:50 UTC) | Database (20:11 UTC) | |
|---|---|---|---|
| Parts | 411 | 411 | Match |
| In stock | 349 | 348 | **Mismatch** |
| Out of stock | 62 | 63 | **Mismatch** |
| Out of stock with ETA | 5 | 5 | Match |
| Soonest ETA | 2026-12-09 | 2026-12-09 | Match |
| Avg lead time | 54 days | 50.6 days | **Mismatch** |

**Why:** a sync ran from 19:54 to 20:03 UTC, after the site reading and before the query. It changed four Ethernet cable parts. One of them, `16-N6LPATCH6BK`, now has 0 in stock and a 21-day lead time.

To test that, this query counts only the out-of-stock cables that sync did not change:

```sql
select count(*) as out_of_stock,
       count(*) filter (where lead_time_days > 0) as with_lead_time,
       sum(lead_time_days) as total_lead_days,
       round(avg(lead_time_days) filter (where lead_time_days > 0), 2) as avg_lead_days
from parts
where category = 'Ethernet Cables / Networking Cables'
  and in_stock_qty = 0
  and last_updated_at < '2026-12-04 19:54:00+00';
```

**Result (21:59 UTC):** 62 out of stock, average 53.6 days, which rounds to the site's 54. Adding `16-N6LPATCH6BK` back gives 63 and 50.6. The database does not keep the old stock figure, but the numbers fit that one part selling out.

**What the average covers:** only out-of-stock parts that state a lead time, which was 10 of the 62. The average for every Ethernet cable with a stated lead time is 26.4 days.

## Why the 23" racks say 2026-11-17 when the last sync was 2026-12-04

**The racks are still being checked. "Data as of" is when a part's data last changed, not when it was last checked.**

- **How it is set:** each sync compares what Mouser sends with what is stored. `data_as_of` moves only if something changed: the part's own values (such as stock or lead time), its prices, its attributes or its incoming shipments. See `UPSERT_PARTS` and `TOUCH_PARTS` in `ingest/sync.py`.
- **Still returned by Mouser:** yes. All 6 racks came back in all 30 keyword runs since 2026-11-17, most recently the one that started 2026-12-04 19:54 UTC. The search that finds them is "rack cage nut".
- **What that means:** the racks' stock (0) and lead time (80 days) were confirmed on 2026-12-04. The site's caption, "Stock and lead time are as of each part's data_as_of", makes them look older than they are. No code was changed.

```sql
-- Which searches find each rack, and when one last did (20:11 UTC)
select p.mouser_part_number,
       p.first_seen_at at time zone 'UTC' as first_seen_utc,
       p.last_updated_at at time zone 'UTC' as last_updated_utc,
       p.data_as_of at time zone 'UTC' as data_as_of_utc,
       count(distinct h.run_started_at) as runs_with_a_hit,
       max(h.run_started_at) at time zone 'UTC' as last_keyword_hit_utc,
       string_agg(distinct k.keyword, ', ') as found_by_keywords
from parts p
left join part_search_hits h on h.part_id = p.part_id
left join search_keywords k on k.keyword_id = h.keyword_id
where p.category = 'Racks & Rack Cabinets'
  and p.rack_width_in = 23
group by p.part_id
order by p.mouser_part_number;

-- Keyword runs since data_as_of, and how many returned each rack (21:59 UTC)
select p.mouser_part_number,
       (select count(distinct run_started_at) from part_search_hits
        where run_started_at > p.data_as_of) as keyword_runs_since,
       count(distinct h.run_started_at) as runs_that_returned_it
from parts p
left join part_search_hits h on h.part_id = p.part_id and h.run_started_at > p.data_as_of
where p.category = 'Racks & Rack Cabinets'
  and p.rack_width_in = 23
group by p.part_id
order by p.mouser_part_number;
```

## Read-only check

`python scripts/test_app_reader.py`, run 2026-12-04 20:11 UTC (2:11 PM CT):

```
Connected as: app_reader
  SELECT  OK      1769
  INSERT  DENIED  InsufficientPrivilege: permission denied for table parts
  DELETE  DENIED  InsufficientPrivilege: permission denied for table parts
```

Reading works and both writes were denied. The script ran locally with `APP_DATABASE_URL` from `.env`, which is the same value Render uses. The setting on Render itself was not opened.
