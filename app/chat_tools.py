"""The chatbot's five tools (Milestone 5, Part B).

The model never touches the database and never writes SQL. It can only ask for one of these
tools by name. Each tool:
  * validates its inputs in code before anything runs,
  * runs fixed SQL with %s parameters, never text pasted into the SQL,
  * connects only as the read-only app_reader role (APP_DATABASE_URL), in a READ ONLY session,
  * returns at most MAX_TOOL_ROWS rows, and never selects parts.raw,
  * returns {"rows", "row_count", "ids", "data_as_of", ...} so every answer can cite its sources.

The SQL follows the website's queries (app/streamlit_app.py and db/queries.sql), so the chatbot
and the site answer the same question the same way.
"""

import json
import logging
import os
import re
from datetime import datetime, timezone

import psycopg

from limits import FRESHNESS_HOURS, MAX_DESCRIPTION_CHARS, MAX_TOOL_ROWS

logger = logging.getLogger(__name__)

# Same category names the website uses (app/streamlit_app.py).
PDU_CATEGORY = "Power Outlet Strips"
RACK_CATEGORY = "Racks & Rack Cabinets"
CABLE_CATEGORIES = (
    "AC Power Cords",
    "Ethernet Cables / Networking Cables",
    "Fiber Optic Cable Assemblies",
)

MIN_AMPS, MAX_AMPS = 1, 60
RACK_WIDTHS = (19, 23)
MAX_SEARCH_CHARS = 50
PART_NUMBER_PATTERN = re.compile(r"[A-Za-z0-9\-/.]{3,40}")
STATEMENT_TIMEOUT = "15s"

NOT_STATED_WIDTH = "not stated - check datasheet"
NOT_STATED_LEAD = "not stated"


class ToolInputError(ValueError):
    """The model sent an argument the tool does not accept. The message goes back to the model."""


# ---------------------------------------------------------------------------
# Database access (read-only)
# ---------------------------------------------------------------------------

def _connect():
    """The only place the chatbot opens a database connection: the read-only app_reader role."""
    url = os.environ.get("APP_DATABASE_URL", "").strip()
    if not url:
        raise RuntimeError("APP_DATABASE_URL is not set")
    conn = psycopg.connect(url, connect_timeout=10)
    conn.read_only = True  # every transaction is READ ONLY, on top of the role's grants
    return conn


def _fetch(sql, params):
    """Run one fixed, parameterized query and return the rows as a list of dicts."""
    with _connect() as conn:
        conn.execute(f"set local statement_timeout = '{STATEMENT_TIMEOUT}'")  # constant, not input
        cur = conn.execute(sql, params)
        columns = [col.name for col in cur.description]
        return [dict(zip(columns, row)) for row in cur.fetchall()]


def _like_pattern(text):
    """Turn search text into an ILIKE pattern value, with the wildcards escaped (same as the site)."""
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


# ---------------------------------------------------------------------------
# Input validation
# ---------------------------------------------------------------------------

def _require_bool(name, value):
    if not isinstance(value, bool):
        raise ToolInputError(f"{name} must be true or false")
    return value


def _require_int(name, value, low, high):
    # bool is a subclass of int in Python, so reject it explicitly.
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise ToolInputError(f"{name} must be a whole number from {low} to {high}")
    return value


def _require_search_text(value):
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ToolInputError("search_text must be text")
    value = value.strip()
    if len(value) > MAX_SEARCH_CHARS:
        raise ToolInputError(f"search_text must be at most {MAX_SEARCH_CHARS} characters")
    if any(not ch.isprintable() for ch in value):
        raise ToolInputError("search_text must be plain text")
    return value


# ---------------------------------------------------------------------------
# Result helpers
# ---------------------------------------------------------------------------

def _iso(value):
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    return str(value)


def _lead(days):
    """lead_time_days = 0 most likely means Mouser gave no figure, so it reads 'not stated'."""
    if days is None or int(days) == 0:
        return NOT_STATED_LEAD
    return f"{int(days)} days"


def _short(text):
    text = (text or "").strip()
    return text if len(text) <= MAX_DESCRIPTION_CHARS else text[: MAX_DESCRIPTION_CHARS - 3] + "..."


def _result(db_rows, rows, **extra):
    """The common result shape.

    db_rows are the rows as the database returned them; rows are what the model sees.
    data_as_of is the newest data_as_of among the rows (oldest_data_as_of the oldest), given once
    for the whole result instead of on every row, to keep the result small.
    """
    stamps = [r["data_as_of"] for r in db_rows if r.get("data_as_of")]
    result = {
        "rows": rows,
        "row_count": len(rows),
        "ids": [r["part_id"] for r in db_rows],
        "data_as_of": _iso(max(stamps)) if stamps else None,
        "oldest_data_as_of": _iso(min(stamps)) if stamps else None,
    }
    result.update(extra)
    return result


def _part_row(r, **extra):
    """The fields the model sees for one part. No product_url (saves tokens), never raw."""
    row = {
        "part_id": r["part_id"],
        "manufacturer": r["manufacturer"],
        "manufacturer_part_number": r["manufacturer_part_number"],
        "mouser_part_number": r["mouser_part_number"],
        "in_stock_qty": r["in_stock_qty"],
        "lead_time": _lead(r["lead_time_days"]),
        "description": _short(r["description"]),
    }
    row.update(extra)
    return row


# ---------------------------------------------------------------------------
# Tool 1: PDUs by stated rating (Q1/Q2, GQ01/GQ02)
# ---------------------------------------------------------------------------

def get_pdus_by_rating(amps, in_stock_only):
    amps = _require_int("amps", amps, MIN_AMPS, MAX_AMPS)
    in_stock_only = _require_bool("in_stock_only", in_stock_only)

    rows = _fetch(
        """
        select p.part_id, m.name as manufacturer, p.manufacturer_part_number,
               p.mouser_part_number, p.rated_amps, p.in_stock_qty, p.lead_time_days,
               p.data_as_of, p.description,
               count(*) over () as total_matching
        from parts p
        join manufacturers m using (manufacturer_id)
        where p.category = %s
          and p.rated_amps = %s
          and (not %s or p.in_stock_qty > 0)
        order by p.in_stock_qty desc, m.name
        limit %s
        """,
        (PDU_CATEGORY, amps, in_stock_only, MAX_TOOL_ROWS),
    )
    summary = _fetch(
        """
        select coalesce(p.rated_amps::text, 'not stated') as rated_amps,
               count(*) as parts,
               count(*) filter (where p.in_stock_qty > 0) as in_stock
        from parts p
        where p.category = %s
        group by p.rated_amps
        order by p.rated_amps nulls last
        limit %s
        """,
        (PDU_CATEGORY, MAX_TOOL_ROWS),
    )
    not_stated = next((s for s in summary if s["rated_amps"] == "not stated"), None)
    total_matching = rows[0]["total_matching"] if rows else 0
    return _result(
        rows,
        [_part_row(r, rated_amps=r["rated_amps"]) for r in rows],
        total_matching=total_matching,
        truncated=total_matching > len(rows),
        in_stock_with_no_stated_rating=int(not_stated["in_stock"]) if not_stated else 0,
        all_with_no_stated_rating=int(not_stated["parts"]) if not_stated else 0,
        rating_summary=[{k: (int(v) if k != "rated_amps" else v) for k, v in s.items()}
                        for s in summary],
        note="rated_amps is the unit's stated rating, often its input, not its per-circuit "
             "breaker rating. Power strips with no stated rating may still be the right part.",
    )


# ---------------------------------------------------------------------------
# Tool 2: racks by stated width (Q3, GQ03/GQ08)
# ---------------------------------------------------------------------------

def get_racks_by_width(width_in, include_unstated):
    if isinstance(width_in, bool) or width_in not in RACK_WIDTHS:
        raise ToolInputError("width_in must be 19 or 23")
    include_unstated = _require_bool("include_unstated", include_unstated)

    rows = _fetch(
        """
        select p.part_id, p.rack_width_in, m.name as manufacturer, p.manufacturer_part_number,
               p.mouser_part_number, p.in_stock_qty, p.lead_time_days, p.data_as_of,
               p.description,
               count(*) over () as total_matching
        from parts p
        join manufacturers m using (manufacturer_id)
        where p.category = %s
          and (p.rack_width_in = %s or (%s and p.rack_width_in is null))
        order by p.rack_width_in nulls last, m.name
        limit %s
        """,
        (RACK_CATEGORY, width_in, include_unstated, MAX_TOOL_ROWS),
    )
    summary = _fetch(
        """
        select coalesce(p.rack_width_in::text, 'not stated') as width_in,
               count(*) as parts,
               count(*) filter (where p.in_stock_qty > 0) as in_stock
        from parts p
        where p.category = %s
        group by p.rack_width_in
        order by p.rack_width_in nulls last
        """,
        (RACK_CATEGORY,),
    )
    total_matching = rows[0]["total_matching"] if rows else 0
    return _result(
        rows,
        [_part_row(r, rack_width=(f'{r["rack_width_in"]} in' if r["rack_width_in"]
                                  else NOT_STATED_WIDTH))
         for r in rows],
        total_matching=total_matching,
        truncated=total_matching > len(rows),
        width_summary=[{k: (int(v) if k != "width_in" else v) for k, v in s.items()}
                       for s in summary],
        note="A rack whose description states no width is not known to be 19 inch. "
             "Check its datasheet.",
    )


# ---------------------------------------------------------------------------
# Tool 3: cables, stock and ETA (Q4, GQ04)
# ---------------------------------------------------------------------------

def _cable_summary_row(s):
    return {
        "category": s["category"],
        "parts": int(s["parts"]),
        "in_stock": int(s["in_stock"]),
        "out_of_stock": int(s["out_of_stock"]),
        "out_of_stock_with_eta": int(s["out_of_stock_with_eta"]),
        "soonest_eta": str(s["soonest_eta"]) if s["soonest_eta"] else "none listed",
        "out_of_stock_lead_not_stated": int(s["out_of_stock_lead_not_stated"]),
    }


def get_cables(in_stock_only, category, search_text=""):
    in_stock_only = _require_bool("in_stock_only", in_stock_only)
    if category not in CABLE_CATEGORIES:
        raise ToolInputError("category must be one of: " + "; ".join(CABLE_CATEGORIES))
    text = _require_search_text(search_text)
    pattern = _like_pattern(text)

    rows = _fetch(
        """
        with next_arrival as (
            select part_id, min(expected_date) as next_date
            from part_on_order
            where expected_date >= current_date
            group by part_id
        )
        select p.part_id, m.name as manufacturer, p.manufacturer_part_number,
               p.mouser_part_number, p.in_stock_qty, n.next_date as next_eta,
               p.lead_time_days, p.data_as_of, p.description,
               count(*) over () as total_matching
        from parts p
        join manufacturers m using (manufacturer_id)
        left join next_arrival n using (part_id)
        where p.category = %s
          and (not %s or p.in_stock_qty > 0)
          and (%s = '' or p.manufacturer_part_number ilike %s
               or p.mouser_part_number ilike %s or p.description ilike %s)
        order by p.in_stock_qty desc, m.name
        limit %s
        """,
        (category, in_stock_only, text, pattern, pattern, pattern, MAX_TOOL_ROWS),
    )
    summary = _fetch(
        """
        with next_arrival as (
            select part_id, min(expected_date) as next_date
            from part_on_order
            where expected_date >= current_date
            group by part_id
        )
        select p.category,
               count(*) as parts,
               count(*) filter (where p.in_stock_qty > 0) as in_stock,
               count(*) filter (where p.in_stock_qty = 0) as out_of_stock,
               count(*) filter (where p.in_stock_qty = 0 and n.part_id is not null)
                   as out_of_stock_with_eta,
               min(n.next_date) filter (where p.in_stock_qty = 0) as soonest_eta,
               count(*) filter (where p.in_stock_qty = 0 and p.lead_time_days = 0)
                   as out_of_stock_lead_not_stated
        from parts p
        left join next_arrival n using (part_id)
        where p.category = any(%s)
        group by p.category
        order by p.category
        """,
        (list(CABLE_CATEGORIES),),
    )
    total_matching = rows[0]["total_matching"] if rows else 0
    return _result(
        rows,
        [_part_row(r, next_eta=(str(r["next_eta"]) if r["next_eta"] else "none listed"))
         for r in rows],
        total_matching=total_matching,
        truncated=total_matching > len(rows),
        summary_all_cable_categories=[_cable_summary_row(s) for s in summary],
        note="Stock is as of data_as_of, not live. A lead time of 0 in the data means "
             "'not stated', not immediate.",
    )


# ---------------------------------------------------------------------------
# Tool 4: one part by exact part number
# ---------------------------------------------------------------------------

def get_part_by_number(part_number):
    if not isinstance(part_number, str) or not PART_NUMBER_PATTERN.fullmatch(part_number.strip()):
        raise ToolInputError(
            "part_number must be 3 to 40 characters: letters, digits, '-', '/' or '.' only"
        )
    part_number = part_number.strip()

    rows = _fetch(
        """
        with next_arrival as (
            select part_id, min(expected_date) as next_date
            from part_on_order
            where expected_date >= current_date
            group by part_id
        )
        select p.part_id, m.name as manufacturer, p.manufacturer_part_number,
               p.mouser_part_number, p.category, p.in_stock_qty, n.next_date as next_eta,
               p.lead_time_days, p.lifecycle_status, p.min_order_qty, p.rated_amps,
               p.rack_width_in, p.tariff_pct, p.data_as_of, p.description,
               (select pb.unit_price from price_breaks pb
                where pb.part_id = p.part_id order by pb.quantity limit 1) as listed_unit_price,
               (select pb.quantity from price_breaks pb
                where pb.part_id = p.part_id order by pb.quantity limit 1) as listed_price_qty
        from parts p
        join manufacturers m using (manufacturer_id)
        left join next_arrival n using (part_id)
        where upper(p.mouser_part_number) = upper(%s)
           or upper(p.manufacturer_part_number) = upper(%s)
        order by p.in_stock_qty desc
        limit %s
        """,
        (part_number, part_number, MAX_TOOL_ROWS),
    )
    out = []
    for r in rows:
        out.append(_part_row(
            r,
            category=r["category"],
            next_eta=str(r["next_eta"]) if r["next_eta"] else "none listed",
            lifecycle_status=r["lifecycle_status"],
            min_order_qty=r["min_order_qty"],
            rated_amps=r["rated_amps"] if r["rated_amps"] is not None else "not stated",
            rack_width=(f'{r["rack_width_in"]} in' if r["rack_width_in"] else NOT_STATED_WIDTH)
            if r["category"] == RACK_CATEGORY else None,
            tariff_pct=str(r["tariff_pct"]) if r["tariff_pct"] is not None else "no tariff notice",
            listed_unit_price_usd=(str(r["listed_unit_price"])
                                   if r["listed_unit_price"] is not None else "not listed"),
            listed_price_min_qty=r["listed_price_qty"],
        ))
    return _result(
        rows,
        out,
        note="Listed price is Mouser's catalog price at the smallest quantity, as of data_as_of. "
             "It is not a quote.",
    )


# ---------------------------------------------------------------------------
# Tool 5: data freshness (sync_runs)
# ---------------------------------------------------------------------------

def get_data_freshness():
    rows = _fetch(
        """
        select run_id, finished_at
        from sync_runs
        where status = %s
        order by finished_at desc
        limit 1
        """,
        ("success",),
    )
    if not rows:
        return {
            "rows": [],
            "row_count": 0,
            "ids": [],
            "data_as_of": None,
            "last_successful_sync": None,
            "age_hours": None,
            "freshness_hours": FRESHNESS_HOURS,
            "stale": True,
            "note": "The data has never been synced successfully.",
        }
    finished_at = rows[0]["finished_at"]
    age_hours = round((datetime.now(timezone.utc) - finished_at).total_seconds() / 3600, 1)
    row = {"run_id": rows[0]["run_id"], "finished_at": _iso(finished_at)}
    return {
        "rows": [row],
        "row_count": 1,
        "ids": [row["run_id"]],
        "data_as_of": _iso(finished_at),
        "last_successful_sync": _iso(finished_at),
        "age_hours": age_hours,
        "freshness_hours": FRESHNESS_HOURS,
        "stale": age_hours > FRESHNESS_HOURS,
    }


# ---------------------------------------------------------------------------
# Tool registry and JSON schemas for function calling
# ---------------------------------------------------------------------------

TOOL_FUNCTIONS = {
    "get_pdus_by_rating": get_pdus_by_rating,
    "get_racks_by_width": get_racks_by_width,
    "get_cables": get_cables,
    "get_part_by_number": get_part_by_number,
    "get_data_freshness": get_data_freshness,
}


def _schema(name, description, properties, required):
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": properties,
                "required": required,
                "additionalProperties": False,
            },
        },
    }


TOOL_SCHEMAS = [
    _schema(
        "get_data_freshness",
        "Returns when the parts data was last synced successfully from Mouser, how many hours "
        "ago that was, and stale=true if it is older than the freshness guarantee. Call this "
        "first for every question.",
        {},
        [],
    ),
    _schema(
        "get_pdus_by_rating",
        "Power outlet strips (PDUs) whose description states a given amp rating. Returns up to "
        f"{MAX_TOOL_ROWS} parts with manufacturer and Mouser part numbers, stock and lead time; "
        "how many power strips state no rating at all; and a count per stated "
        "rating. The rating is the unit's stated rating, often its input, not per-circuit.",
        {
            "amps": {"type": "integer", "minimum": MIN_AMPS, "maximum": MAX_AMPS,
                     "description": f"Stated amp rating, a whole number from {MIN_AMPS} to "
                                    f"{MAX_AMPS}, for example 20."},
            "in_stock_only": {"type": "boolean",
                              "description": "true to return only parts with stock above 0."},
        },
        ["amps", "in_stock_only"],
    ),
    _schema(
        "get_racks_by_width",
        "Racks and rack cabinets whose description states a 19 or 23 inch width. Can also "
        "return racks that state no width, flagged 'not stated - check datasheet'. Also returns "
        "a count per stated width, including 'not stated'. Never treat an unstated width as 19.",
        {
            "width_in": {"type": "integer", "enum": list(RACK_WIDTHS),
                         "description": "Stated rack width in inches: 19 or 23."},
            "include_unstated": {"type": "boolean",
                                 "description": "true to also return racks that state no width."},
        },
        ["width_in", "include_unstated"],
    ),
    _schema(
        "get_cables",
        "Cables in one category with stock, next expected arrival date (ETA) and lead time, "
        f"up to {MAX_TOOL_ROWS} parts. Always also returns a summary for all three cable "
        "categories: in stock, out of stock, out of stock with an ETA, soonest ETA, and out of "
        "stock with lead time not stated. A lead time of 0 in the data is reported as "
        "'not stated'.",
        {
            "in_stock_only": {"type": "boolean",
                              "description": "true to return only parts with stock above 0."},
            "category": {"type": "string", "enum": list(CABLE_CATEGORIES),
                         "description": "Exactly one of the listed cable categories."},
            "search_text": {"type": "string", "maxLength": MAX_SEARCH_CHARS,
                            "description": "Optional text to match in the part numbers or "
                                           "description, for example 'cat6a'. Empty for all."},
        },
        ["in_stock_only", "category", "search_text"],
    ),
    _schema(
        "get_part_by_number",
        "Looks up one part by its exact Mouser part number or manufacturer part number. "
        "Returns its manufacturer, category, stock, ETA, lead time, lifecycle status, minimum "
        "order, stated rating or width, tariff notice, and listed price at the smallest "
        "quantity (not a quote). Returns no rows if the number is not in the data.",
        {
            "part_number": {"type": "string", "minLength": 3, "maxLength": 40,
                            "description": "The exact part number: letters, digits, '-', '/' "
                                           "or '.' only."},
        },
        ["part_number"],
    ),
]


def run_tool(name, arguments):
    """Run one tool call by name. Returns (result_dict, error_text). Never raises.

    error_text is None on success. Errors are short and safe to show the model: an input error
    names the bad argument; a database error says only that the data is unavailable.
    """
    function = TOOL_FUNCTIONS.get(name)
    if function is None:
        return None, f"Unknown tool: {name}"
    if not isinstance(arguments, dict):
        return None, "Arguments must be a JSON object"
    try:
        return function(**arguments), None
    except ToolInputError as e:
        return None, f"Invalid input: {e}"
    except TypeError:
        # Missing or unexpected argument names.
        return None, "Invalid input: wrong or missing arguments for this tool"
    except (RuntimeError, psycopg.Error) as e:
        # Log the type only: the text of a connection error can contain the connection string.
        logger.warning("Chat tool %s failed: %s", name, type(e).__name__)
        return None, "The data is unavailable right now."


def to_json(result):
    """Compact JSON for the model. Dates and decimals become text."""
    return json.dumps(result, default=str, separators=(",", ":"))
