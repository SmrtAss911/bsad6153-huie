"""Datacenter Parts Lookup: PDUs, racks and cables from the Mouser catalog.

Run it locally from the project folder:

    streamlit run app/streamlit_app.py

Rules this file follows:
  * It connects ONLY as the read-only role (APP_DATABASE_URL), never as the owner.
  * Every user value goes into SQL as a %s parameter, never pasted into the SQL text.
  * It never selects parts.raw (Mouser's full API response).
  * Anything that spends money (the chatbot) or acts (the agent) sits behind the sign-in.
  * The chatbot (Milestone 5) is app/chatbot.py; its tools are app/chat_tools.py and its
    limits are app/limits.py. The chat box shows only when signed_in() is true.
  * The agent (Milestone 6) is app/agent.py; it writes only through agent_writer
    (AGENT_DATABASE_URL). Proposals are listed and reviewed through app/agent_review.py, whose
    review_proposal() is this site's ONE write: status, reviewed_at and reviewer_note only.
    The agent section shows only when signed_in() is true.

The page is drawn in main(), so the query functions can be imported for testing
without drawing the page.
"""

import hmac
import json
import logging
import os
import re
import sys
from datetime import datetime, timezone
from urllib.parse import unquote

import pandas as pd
import psycopg
import streamlit as st
from dotenv import load_dotenv

from agent import run_agent
from agent_review import list_proposals, list_runs, review_proposal
from chatbot import answer_question
from limits import (
    AGENT_MAX_GOAL_CHARS,
    AGENT_MAX_NOTE_CHARS,
    AGENT_MAX_RUNS_PER_SESSION,
    AGENT_NOT_CONFIGURED_MESSAGE,
    AGENT_SESSION_LIMIT_MESSAGE,
    MAX_MESSAGES_PER_SESSION,
    MAX_QUESTION_CHARS,
    SESSION_LIMIT_MESSAGE,
)

# Locally, secrets come from .env. On Render they come from the service's environment settings.
load_dotenv()

# Setup hints and database errors go to the server log, never to the page.
# basicConfig does nothing if logging is already configured.
logging.basicConfig(level=logging.INFO, stream=sys.stdout)
logger = logging.getLogger(__name__)

# Milestone 3 freshness guarantee: 12-hour sync schedule plus 1 hour for GitHub delays.
FRESHNESS_HOURS = float(os.environ.get("FRESHNESS_HOURS", "13"))

# 15 minutes. The sync runs every 12 hours, so the cache never hides a new sync for long,
# and it keeps the free database from being queried on every click.
CACHE_TTL_SECONDS = 900

# Most rows a detail table shows. Mouser's terms restrict redistributing their data.
MAX_ROWS = 200

PDU_CATEGORY = "Power Outlet Strips"
RACK_CATEGORY = "Racks & Rack Cabinets"
CABLE_CATEGORIES = (
    "AC Power Cords",
    "Ethernet Cables / Networking Cables",
    "Fiber Optic Cable Assemblies",
)

UNAVAILABLE_MESSAGE = "The data is unavailable right now. Please try again in a minute."
NOT_AVAILABLE_MESSAGE = "Data is not available right now."
NO_MATCH_MESSAGE = "No parts match."

# The Assistant section (sign-in, chatbot) is on from Milestone 5. The chat itself still
# shows only to signed-in visitors.
SHOW_ASSISTANT = True


# ---------------------------------------------------------------------------
# Database access
# ---------------------------------------------------------------------------

def _connect():
    """The only place this app opens a database connection: read-only app_reader role."""
    conn = psycopg.connect(os.environ["APP_DATABASE_URL"].strip(), connect_timeout=10)
    conn.read_only = True  # second layer: every transaction is READ ONLY, on top of the role's grants
    return conn


def _log_db_error(e):
    """Log why the database failed. A malformed URL can put the password in the error, so mask it."""
    url = os.environ.get("APP_DATABASE_URL", "").strip()
    password = url.partition("://")[2].rpartition("@")[0].partition(":")[2]
    secrets = {url, password, unquote(password), *re.split(r"[@:/?#\s]", password)} - {""}
    text = str(e)
    for secret in sorted(secrets, key=len, reverse=True):
        text = text.replace(secret, "***")
    logger.warning("Database error: %s: %s", type(e).__name__, text)


def _fetch_df(sql, params):
    """Run one parameterized query and return the rows as a DataFrame."""
    with _connect() as conn:
        cur = conn.execute(sql, params)
        columns = [col.name for col in cur.description]
        rows = cur.fetchall()
    return pd.DataFrame(rows, columns=columns)


def _like_pattern(text):
    """Turn search text into an ILIKE pattern value. Escapes the wildcards so they match literally."""
    text = (text or "").strip()
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return text, f"%{escaped}%"


@st.cache_data(ttl=CACHE_TTL_SECONDS)
def _query_latest_successful_sync():
    # Streamlit caches only successful results, never errors, so a brief database
    # outage doesn't stay on screen for the whole TTL.
    with _connect() as conn:
        # The value goes in as a parameter (%s), never pasted into the SQL text.
        row = conn.execute(
            "select max(finished_at) from sync_runs where status = %s", ("success",)
        ).fetchone()
    return row[0]


@st.cache_data(ttl=CACHE_TTL_SECONDS)
def query_pdu_ratings(category=PDU_CATEGORY):
    """The amp ratings that power strips state, for the filter's choices."""
    df = _fetch_df(
        """
        select distinct p.rated_amps
        from parts p
        where p.category = %s
          and p.rated_amps is not null
        order by p.rated_amps
        """,
        (category,),
    )
    return [int(a) for a in df["rated_amps"]]


@st.cache_data(ttl=CACHE_TTL_SECONDS)
def query_pdu_rating_summary(category=PDU_CATEGORY):
    """Q2: how many power strips state each rating, including 'not stated'."""
    return _fetch_df(
        """
        select coalesce(p.rated_amps::text, 'not stated') as rated_amps,
               count(*) as parts,
               count(*) filter (where p.in_stock_qty > 0) as in_stock,
               round(100.0 * count(*) / sum(count(*)) over (), 1) as pct_of_power_strips,
               max(p.data_as_of) as data_as_of
        from parts p
        where p.category = %s
        group by p.rated_amps
        order by parts desc
        """,
        (category,),
    )


@st.cache_data(ttl=CACHE_TTL_SECONDS)
def query_pdus(rated_amps, in_stock_only, search_text, category=PDU_CATEGORY):
    """Q1: power strips that state the chosen rating. rated_amps=None means 'not stated'."""
    text, pattern = _like_pattern(search_text)
    return _fetch_df(
        """
        select m.name as manufacturer, p.manufacturer_part_number, p.mouser_part_number,
               p.rated_amps, p.in_stock_qty, p.lead_time_days, p.data_as_of,
               p.product_url, p.description
        from parts p
        join manufacturers m using (manufacturer_id)
        where p.category = %s
          and p.rated_amps is not distinct from %s
          and (not %s or p.in_stock_qty > 0)
          and (%s = '' or p.manufacturer_part_number ilike %s or p.mouser_part_number ilike %s)
        order by p.in_stock_qty desc, m.name
        limit %s
        """,
        (category, rated_amps, in_stock_only, text, pattern, pattern, MAX_ROWS),
    )


@st.cache_data(ttl=CACHE_TTL_SECONDS)
def query_racks(width_in, show_all_widths, search_text, category=RACK_CATEGORY):
    """Q3: racks by stated width. width_in=None (with show_all_widths False) means 'not stated'."""
    text, pattern = _like_pattern(search_text)
    return _fetch_df(
        """
        select p.rack_width_in, m.name as manufacturer, p.manufacturer_part_number,
               p.mouser_part_number, p.in_stock_qty, p.lead_time_days, p.data_as_of,
               p.product_url, p.description
        from parts p
        join manufacturers m using (manufacturer_id)
        where p.category = %s
          and (%s or p.rack_width_in is not distinct from %s)
          and (%s = '' or p.manufacturer_part_number ilike %s or p.mouser_part_number ilike %s)
        order by p.rack_width_in nulls last, m.name
        limit %s
        """,
        (category, show_all_widths, width_in, text, pattern, pattern, MAX_ROWS),
    )


@st.cache_data(ttl=CACHE_TTL_SECONDS)
def query_cable_summary(categories=CABLE_CATEGORIES):
    """Q4: cables in stock per category, and whether the out-of-stock ones have an ETA."""
    return _fetch_df(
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
               count(*) filter (where p.in_stock_qty = 0 and n.part_id is not null) as out_of_stock_with_eta,
               min(n.next_date) filter (where p.in_stock_qty = 0) as soonest_eta,
               count(*) filter (where p.in_stock_qty = 0 and p.lead_time_days = 0) as out_of_stock_lead_not_stated,
               round(avg(p.lead_time_days) filter (where p.in_stock_qty = 0 and p.lead_time_days > 0)) as avg_lead_days_when_stated,
               max(p.data_as_of) as data_as_of
        from parts p
        left join next_arrival n using (part_id)
        where p.category = any(%s)
        group by p.category
        order by p.category
        """,
        (list(categories),),
    )


@st.cache_data(ttl=CACHE_TTL_SECONDS)
def query_cables(category, stock_status, search_text):
    """Q4 detail: one cable category's parts with their next ETA. stock_status is all, in or out."""
    text, pattern = _like_pattern(search_text)
    return _fetch_df(
        """
        with next_arrival as (
            select part_id, min(expected_date) as next_date
            from part_on_order
            where expected_date >= current_date
            group by part_id
        )
        select m.name as manufacturer, p.manufacturer_part_number, p.mouser_part_number,
               p.in_stock_qty, n.next_date as next_eta, p.lead_time_days, p.data_as_of,
               p.product_url, p.description
        from parts p
        join manufacturers m using (manufacturer_id)
        left join next_arrival n using (part_id)
        where p.category = %s
          and (%s = 'all'
               or (%s = 'in' and p.in_stock_qty > 0)
               or (%s = 'out' and p.in_stock_qty = 0))
          and (%s = '' or p.manufacturer_part_number ilike %s or p.mouser_part_number ilike %s)
        order by p.in_stock_qty desc, m.name
        limit %s
        """,
        (category, stock_status, stock_status, stock_status, text, pattern, pattern, MAX_ROWS),
    )


# ---------------------------------------------------------------------------
# Freshness, errors and display helpers
# ---------------------------------------------------------------------------

def latest_successful_sync():
    """Return (finished_at, state). state explains what happened, so the page can say it plainly."""
    if not os.environ.get("APP_DATABASE_URL"):
        return None, "not_configured"
    try:
        return _query_latest_successful_sync(), "ok"
    except psycopg.errors.UndefinedTable as e:
        _log_db_error(e)
        return None, "no_sync_runs"
    except psycopg.Error as e:
        _log_db_error(e)
        # Never show the raw error to visitors: it can reveal details about your database.
        return None, "db_error"


def freshness_banner():
    finished_at, state = latest_successful_sync()
    if state == "not_configured":
        logger.warning("APP_DATABASE_URL is not set. Add it to .env locally, or to Render's environment.")
        st.info(NOT_AVAILABLE_MESSAGE)
    elif state == "no_sync_runs":
        logger.warning("The sync_runs table does not exist. Create it with db/schema.sql.")
        st.info(NOT_AVAILABLE_MESSAGE)
    elif state == "db_error":
        st.warning(UNAVAILABLE_MESSAGE)
    elif finished_at is None:
        st.warning("The data has never been synced successfully.")
    else:
        hours_old = (datetime.now(timezone.utc) - finished_at).total_seconds() / 3600
        message = f"Data last updated {finished_at:%Y-%m-%d %H:%M} UTC ({hours_old:.1f} hours ago)."
        if hours_old > FRESHNESS_HOURS:
            st.warning("This data may be out of date. " + message)
        else:
            st.success(message)


def load(query_fn, *args):
    """Run a query function. Returns None after showing a plain message if it can't run."""
    if not os.environ.get("APP_DATABASE_URL"):
        st.info(NOT_AVAILABLE_MESSAGE)
        return None
    try:
        return query_fn(*args)
    except psycopg.Error as e:
        _log_db_error(e)
        # Plain message only: the exception text can reveal details about the database.
        st.warning(UNAVAILABLE_MESSAGE)
        return None


def _format_as_of(value):
    if value is None or pd.isna(value):
        return ""
    return f"{pd.Timestamp(value).tz_convert('UTC'):%Y-%m-%d %H:%M} UTC"


def _format_lead(days):
    """lead_time_days = 0 most likely means Mouser gave no figure, so it reads 'not stated'."""
    if days is None or pd.isna(days) or int(days) == 0:
        return "not stated"
    return f"{int(days)} days"


def show_parts_table(df, columns, labels):
    """Show a detail table with lead time, data_as_of and a 'View on Mouser' link."""
    if df is None:
        return
    if df.empty:
        st.info(NO_MATCH_MESSAGE)
        return
    df = df.copy()
    df["lead_time_days"] = df["lead_time_days"].map(_format_lead)
    df["data_as_of"] = df["data_as_of"].map(_format_as_of)
    st.dataframe(
        df[columns].rename(columns=labels),
        hide_index=True,
        use_container_width=True,
        column_config={
            labels.get("product_url", "product_url"): st.column_config.LinkColumn(
                "Mouser page", display_text="View on Mouser"
            ),
        },
    )
    if len(df) >= MAX_ROWS:
        st.caption(f"Showing the first {MAX_ROWS} parts. Narrow the filters to see others.")


def attribution():
    st.caption(
        "Data from [Mouser Electronics](https://www.mouser.com). Stock and lead time are as of "
        "each part's data_as_of, not live. Not a price quote or a recommendation."
    )


COMMON_LABELS = {
    "manufacturer": "Manufacturer",
    "manufacturer_part_number": "Manufacturer part #",
    "mouser_part_number": "Mouser part #",
    "in_stock_qty": "In stock",
    "lead_time_days": "Lead time",
    "data_as_of": "Data as of",
    "product_url": "Mouser page",
    "description": "Description",
}


# ---------------------------------------------------------------------------
# Views
# ---------------------------------------------------------------------------

def pdu_view():
    st.subheader("PDUs by stated rating")
    st.write(
        "Which power strips state the rating you need, and how many state no rating at all? "
        "A stated rating is the unit's rating, often its input, not its per-circuit breaker rating."
    )

    summary = load(query_pdu_rating_summary)
    if summary is not None and not summary.empty:
        total = int(summary["in_stock"].sum())
        not_stated = int(summary.loc[summary["rated_amps"] == "not stated", "in_stock"].sum())
        if not_stated > 0:
            st.info(
                f"{not_stated} of {total} in-stock power strips state no amp rating, "
                "so a filter on amps alone misses them. Check those datasheets."
            )
        with st.expander("Ratings stated across all power strips"):
            shown = summary.copy()
            shown["data_as_of"] = shown["data_as_of"].map(_format_as_of)
            st.dataframe(
                shown.rename(columns={
                    "rated_amps": "Stated rating (A)",
                    "parts": "Parts",
                    "in_stock": "In stock",
                    "pct_of_power_strips": "% of power strips",
                    "data_as_of": "Newest data as of",
                }),
                hide_index=True,
                use_container_width=True,
            )

    ratings = load(query_pdu_ratings)
    if ratings is None:
        return
    options = ratings + [None]
    default = options.index(20) if 20 in options else 0
    col1, col2, col3 = st.columns([1, 1, 2])
    amps = col1.selectbox(
        "Stated rating",
        options,
        index=default,
        format_func=lambda a: "Not stated" if a is None else f"{a} A",
        key="pdu_amps",
    )
    in_stock_only = col2.checkbox("In stock only", value=True, key="pdu_in_stock")
    search = col3.text_input("Search part number", key="pdu_search")

    df = load(query_pdus, amps, in_stock_only, search)
    show_parts_table(
        df,
        ["manufacturer", "manufacturer_part_number", "mouser_part_number", "rated_amps",
         "in_stock_qty", "lead_time_days", "data_as_of", "product_url", "description"],
        {**COMMON_LABELS, "rated_amps": "Stated rating (A)"},
    )
    attribution()


def rack_view():
    st.subheader("Racks by stated width")
    st.write(
        "Which racks state a 19\" or 23\" width, and which state none? "
        "A rack that states no width is not necessarily 19\": check its datasheet."
    )
    col1, col2 = st.columns([1, 2])
    choice = col1.radio(
        "Stated width", ["All", "19 in", "23 in", "Not stated"], horizontal=True, key="rack_width"
    )
    search = col2.text_input("Search part number", key="rack_search")
    width = {"All": None, "19 in": 19, "23 in": 23, "Not stated": None}[choice]

    df = load(query_racks, width, choice == "All", search)
    if df is not None and not df.empty:
        df = df.copy()
        df["rack_width_in"] = df["rack_width_in"].map(
            lambda w: "not stated - check datasheet" if w is None or pd.isna(w) else f'{int(w)}"'
        )
    show_parts_table(
        df,
        ["rack_width_in", "manufacturer", "manufacturer_part_number", "mouser_part_number",
         "in_stock_qty", "lead_time_days", "data_as_of", "product_url", "description"],
        {**COMMON_LABELS, "rack_width_in": "Stated width"},
    )
    attribution()


def cable_view():
    st.subheader("Cables in stock and ETA")
    st.write("Which cables are in stock, and do the out-of-stock ones have an expected arrival date?")

    summary = load(query_cable_summary)
    if summary is not None:
        if summary.empty:
            st.info(NO_MATCH_MESSAGE)
        else:
            shown = summary.copy()
            shown["soonest_eta"] = shown["soonest_eta"].map(
                lambda d: "none listed" if d is None or pd.isna(d) else str(d)
            )
            shown["avg_lead_days_when_stated"] = shown["avg_lead_days_when_stated"].map(
                lambda d: "not stated" if d is None or pd.isna(d) else f"{int(d)} days"
            )
            shown["data_as_of"] = shown["data_as_of"].map(_format_as_of)
            st.dataframe(
                shown.rename(columns={
                    "category": "Category",
                    "parts": "Parts",
                    "in_stock": "In stock",
                    "out_of_stock": "Out of stock",
                    "out_of_stock_with_eta": "Out of stock with ETA",
                    "soonest_eta": "Soonest ETA",
                    "out_of_stock_lead_not_stated": "Out of stock, lead time not stated",
                    "avg_lead_days_when_stated": "Avg lead time (when stated)",
                    "data_as_of": "Newest data as of",
                }),
                hide_index=True,
                use_container_width=True,
            )

    col1, col2, col3 = st.columns([2, 2, 2])
    category = col1.selectbox("Cable category", CABLE_CATEGORIES, key="cable_category")
    status_label = col2.radio(
        "Stock", ["All", "In stock", "Out of stock"], horizontal=True, key="cable_stock"
    )
    search = col3.text_input("Search part number", key="cable_search")
    status = {"All": "all", "In stock": "in", "Out of stock": "out"}[status_label]

    df = load(query_cables, category, status, search)
    if df is not None and not df.empty:
        df = df.copy()
        df["next_eta"] = df["next_eta"].map(
            lambda d: "none listed" if d is None or pd.isna(d) else str(d)
        )
    show_parts_table(
        df,
        ["manufacturer", "manufacturer_part_number", "mouser_part_number", "in_stock_qty",
         "next_eta", "lead_time_days", "data_as_of", "product_url", "description"],
        {**COMMON_LABELS, "next_eta": "Next ETA"},
    )
    attribution()


# ---------------------------------------------------------------------------
# Sign-in (Milestone 5)
# ---------------------------------------------------------------------------

def signed_in():
    """Simple password sign-in for the parts of the site that spend money or take actions.

    The password lives in the APP_PASSWORD environment variable, never in code. Share it
    with the instructors privately. An alternative is Streamlit's built-in st.login(),
    which signs people in with an identity provider such as Google; it needs extra setup.
    """
    if st.session_state.get("signed_in"):
        return True
    expected = os.environ.get("APP_PASSWORD", "")
    if not expected:
        st.info("Sign-in isn't set up yet. Add APP_PASSWORD to your environment (Week 5).")
        return False
    with st.form("sign_in"):
        attempt = st.text_input("Password", type="password")
        if st.form_submit_button("Sign in"):
            # compare_digest avoids leaking information through timing differences.
            if hmac.compare_digest(attempt.encode(), expected.encode()):
                st.session_state["signed_in"] = True
                st.rerun()
            else:
                st.error("That password is incorrect.")
    return False


# ---------------------------------------------------------------------------
# Chatbot (Milestone 5): shown only when signed in
# ---------------------------------------------------------------------------

def _plain(text):
    """Streamlit reads $...$ as math, so prices like $7.27 would vanish. Escape the dollar signs."""
    return text.replace("$", "\\$")


def show_trace(trace):
    """Under each answer: tool calls with arguments, row counts, IDs, tokens, cost and time."""
    with st.expander("Trace"):
        st.caption(
            f"Model: {trace['model']} · Outcome: {trace['outcome']} · "
            f"Model calls: {trace['model_calls']} · "
            f"Tokens in/out: {trace['input_tokens']:,}/{trace['output_tokens']:,} · "
            f"Cost: ${trace['cost_usd']:.4f} (free tier) · "
            f"Response time: {trace['response_seconds']:.2f} s"
        )
        if not trace["tool_calls"]:
            st.write("No tools ran for this answer.")
            return
        st.dataframe(
            pd.DataFrame([
                {
                    "Tool": c["tool"],
                    "Called by": c["called_by"],
                    "Arguments": json.dumps(c["arguments"], default=str),
                    "Rows": c["row_count"],
                    "Total matching": "" if c["total_matching"] is None else str(c["total_matching"]),
                    "IDs": ", ".join(str(i) for i in c["ids"][:20])
                           + (f" (+{len(c['ids']) - 20} more)" if len(c["ids"]) > 20 else ""),
                    "Data as of": c["data_as_of"] or "",
                    "Error": c["error"] or "",
                }
                for c in trace["tool_calls"]
            ]),
            hide_index=True,
            width="stretch",
        )


def chat_view():
    """The chat box. Only called after signed_in() is true."""
    st.write(
        "Ask about the PDUs, racks and cables in this data. Answers come only from the database, "
        "with their sources. It looks things up; it does not recommend or order parts."
    )
    attribution()
    history = st.session_state.setdefault("chat_history", [])
    for turn in history:
        with st.chat_message(turn["role"]):
            st.markdown(_plain(turn["content"]))
            if turn.get("trace"):
                show_trace(turn["trace"])

    asked = sum(1 for t in history if t["role"] == "user")
    if asked >= MAX_MESSAGES_PER_SESSION:
        st.info(SESSION_LIMIT_MESSAGE)
        return
    st.caption(f"Question {asked + 1} of {MAX_MESSAGES_PER_SESSION} this session.")

    question = st.chat_input("Ask about PDUs, racks or cables", max_chars=MAX_QUESTION_CHARS)
    if not question:
        return
    with st.chat_message("user"):
        st.markdown(_plain(question))
    with st.chat_message("assistant"):
        with st.spinner("Looking it up..."):
            # Only role and text go back to the model, never earlier traces.
            result = answer_question(
                question, [{"role": t["role"], "content": t["content"]} for t in history]
            )
        st.markdown(_plain(result["answer"]))
        show_trace(result["trace"])
    history.append({"role": "user", "content": question})
    history.append({"role": "assistant", "content": result["answer"], "trace": result["trace"]})
    st.rerun()  # redraw from history so the question counter and chat box are current


# ---------------------------------------------------------------------------
# Agent (Milestone 6): shown only when signed in
# ---------------------------------------------------------------------------

AGENT_PLACEHOLDER = (
    "4 x Tripp Lite RS1215-20\n"
    "2 x APC AP7901B\n"
    "100 x Cat6A 3 ft patch cable, any brand"
)


def _utc(value):
    return f"{value.astimezone(timezone.utc):%Y-%m-%d %H:%M} UTC" if value else ""


def _trace_cell(value):
    if value is None or value == [] or value == {}:
        return ""
    if isinstance(value, (dict, list)):
        return json.dumps(value, default=str)
    return str(value)


def show_agent_trace(steps, label="Trace"):
    """Every step the agent took: model decisions, tools, arguments, results, checks, tokens."""
    with st.expander(f"{label} ({len(steps or [])} steps)"):
        if not steps:
            st.write("No steps recorded.")
            return
        rows = []
        for s in steps:
            what = s.get("tool") or ", ".join(s.get("decision") or []) or s.get("check") or ""
            if s.get("kind") == "end":
                what = f"{s.get('status')} ({s.get('outcome')})"
            detail = (s.get("result") or s.get("reason") or s.get("message")
                      or (s.get("text") if s.get("kind") == "model" else None)
                      or (f"proposal {s['proposal_id']} saved as pending" if s.get("kind") == "saved"
                          else None)
                      or (f"missing {s.get('missing')}, not returned {s.get('not_returned_by_a_tool')}"
                          if s.get("kind") == "check" else None)
                      or s.get("goal"))
            rows.append({
                "#": _trace_cell(s.get("n")),
                "Time (s)": _trace_cell(s.get("t")),
                "Kind": s.get("kind"),
                "By": s.get("called_by") or ("model" if s.get("kind") == "model" else "code"),
                "What": what,
                "Arguments": _trace_cell(s.get("arguments")),
                "Result": _trace_cell(detail),
                "IDs": _trace_cell(s.get("ids") or s.get("cited")),
                "Tokens in/out": (f"{s['tokens_in']}/{s['tokens_out']}"
                                  if s.get("kind") in ("model", "end") else ""),
                "Error": _trace_cell(s.get("error")),
            })
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")


def show_evidence(evidence):
    """One row per requested line: what the agent chose, and the database record it cited."""
    lines = (evidence or {}).get("lines") or []
    if not lines:
        return
    rows = []
    for e in lines:
        r = e.get("record") or {}
        rows.append({
            "Line": _trace_cell(e.get("line")),
            "Requested": e.get("request"),
            "Action": e.get("action"),
            "part_id": _trace_cell(e.get("part_id")),
            "Mouser part #": r.get("mouser_part_number", ""),
            "Manufacturer": r.get("manufacturer", ""),
            "Qty": _trace_cell(e.get("quantity")),
            "In stock": _trace_cell(r.get("in_stock_qty")),
            "Lead time": r.get("lead_time", ""),
            "Unit price (USD)": r.get("unit_price_usd") or "",
            "Data as of": r.get("data_as_of", ""),
            "Also checked": ", ".join(str(i) for i in e.get("checked_part_ids") or []),
            "Reason": e.get("reason"),
        })
    st.markdown("**Evidence** (records cited, as checked by code)")
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")


def _review(proposal_id, decision, note):
    try:
        changed = review_proposal(proposal_id, decision, note)
    except ValueError as e:
        st.warning(str(e))
        return
    except psycopg.Error as e:
        _log_db_error(e)
        st.warning(UNAVAILABLE_MESSAGE)
        return
    if changed:
        st.session_state["agent_flash"] = f"Proposal {proposal_id} {decision}."
        st.rerun()
    else:
        st.info("That proposal was already reviewed.")


def proposals_view():
    st.markdown("#### Proposals")
    flash = st.session_state.pop("agent_flash", None)
    if flash:
        st.success(flash)
    if not os.environ.get("APP_DATABASE_URL"):
        st.info(NOT_AVAILABLE_MESSAGE)
        return
    try:
        proposals = list_proposals()
        runs = list_runs()
    except psycopg.errors.UndefinedTable as e:
        _log_db_error(e)
        logger.warning("The agent tables do not exist. Run db/migrations/m6_agent.sql.")
        st.info("No proposals yet: the agent's tables are not set up.")
        return
    except psycopg.Error as e:
        _log_db_error(e)
        st.warning(UNAVAILABLE_MESSAGE)
        return

    if not proposals:
        st.info("No proposals yet.")
    for p in proposals:
        created = _utc(p["created_at"])
        label = f"Proposal {p['proposal_id']} · {p['status']} · run {p['run_id']} · {created}"
        with st.expander(label, expanded=p["status"] == "pending"):
            st.caption("Parts list: " + p["goal"].replace("\n", " / "))
            st.markdown(_plain(p["content"]))
            show_evidence(p["evidence"])
            show_agent_trace(p["steps"], label=f"Trace of run {p['run_id']}")
            if p["status"] == "pending":
                note = st.text_input("Reviewer note (optional)", max_chars=AGENT_MAX_NOTE_CHARS,
                                     key=f"note_{p['proposal_id']}")
                col1, col2, _ = st.columns([1, 1, 4])
                if col1.button("Accept", key=f"accept_{p['proposal_id']}", type="primary"):
                    _review(p["proposal_id"], "accepted", note)
                if col2.button("Reject", key=f"reject_{p['proposal_id']}"):
                    _review(p["proposal_id"], "rejected", note)
            else:
                reviewed = _utc(p["reviewed_at"])
                st.write(f"**{p['status'].capitalize()}** {reviewed}"
                         + (f". Note: {p['reviewer_note']}" if p["reviewer_note"] else ""))

    with st.expander("Recent agent runs, including runs that proposed nothing"):
        if not runs:
            st.write("No runs yet.")
            return
        def outcome(steps):
            ends = [s for s in steps or [] if s.get("kind") == "end"]
            return ends[-1].get("outcome", "") if ends else ""
        st.dataframe(pd.DataFrame([{
            "Run": r["run_id"],
            "Started": _utc(r["started_at"]),
            "Status": r["status"],
            "Outcome": outcome(r["steps"]),
            "Proposal": _trace_cell(r["proposal_id"]),
            "Tokens in/out": f"{r['tokens_in']:,}/{r['tokens_out']:,}",
            "Cost (USD)": f"{r['cost_usd']:.4f}",
            "Parts list": r["goal"].replace("\n", " / ")[:120],
        } for r in runs]), hide_index=True, width="stretch")
        chosen = st.selectbox("Show the trace of run", [r["run_id"] for r in runs], key="agent_run_pick")
        picked = next(r for r in runs if r["run_id"] == chosen)
        show_agent_trace(picked["steps"], label=f"Trace of run {chosen}")


def agent_view():
    """The agent: Run button, progress, the latest result, and the proposals. Only called after
    signed_in() is true."""
    st.write(
        "Enter a parts list, one item per line. The agent checks price, stock and lead time in "
        "this data and proposes one Mouser order, grouped by manufacturer, citing the part "
        "records it used. Commodity items may get an alternate by spec; PDUs and racks asked for "
        "by model are never substituted. It never orders or approves anything: you accept or "
        "reject each proposal below."
    )
    attribution()
    configured = bool(os.environ.get("AGENT_DATABASE_URL", "").strip())
    if not configured:
        logger.warning("AGENT_DATABASE_URL is not set. Add it to .env locally, or to Render's environment.")
        st.info(AGENT_NOT_CONFIGURED_MESSAGE)
    used = st.session_state.get("agent_runs_used", 0)
    at_limit = used >= AGENT_MAX_RUNS_PER_SESSION

    with st.form("agent_form"):
        goal = st.text_area("Parts list", max_chars=AGENT_MAX_GOAL_CHARS, height=140,
                            placeholder=AGENT_PLACEHOLDER)
        clicked = st.form_submit_button("Run agent", type="primary",
                                        disabled=not configured or at_limit)
    if at_limit:
        st.info(AGENT_SESSION_LIMIT_MESSAGE)
    else:
        st.caption(f"Run {used + 1} of {AGENT_MAX_RUNS_PER_SESSION} this session.")

    if clicked and configured and not at_limit:
        with st.status("Running the agent...", expanded=True) as status:
            result = run_agent(goal, progress=status.write)
            ok = result["status"] in ("proposed", "declined")
            status.update(label=f"Agent finished: {result['status']}",
                          state="complete" if ok else "error", expanded=False)
        if result["status"] not in ("refused", "not_configured"):
            st.session_state["agent_runs_used"] = used + 1
        st.session_state["agent_last"] = result
        st.rerun()  # redraw so the run counter and the proposal list include this run

    last = st.session_state.get("agent_last")
    if last:
        box = st.success if last["status"] == "proposed" else st.info
        box(_plain(f"Last run{' ' + str(last['run_id']) if last['run_id'] else ''}: "
                   f"{last['message']}"))
        if last["steps"]:
            st.caption(f"Model calls: {last['model_calls']} · Tokens in/out: "
                       f"{last['tokens_in']:,}/{last['tokens_out']:,} · "
                       f"Cost: ${last['cost_usd']:.4f} (free tier) · Time: {last['seconds']:.2f} s")
            show_agent_trace(last["steps"], label="Trace of the last run")

    proposals_view()


# ---------------------------------------------------------------------------
# Page
# ---------------------------------------------------------------------------

def main():
    st.set_page_config(page_title="Datacenter Parts Lookup", page_icon=":bar_chart:", layout="wide")

    # Hide the dataframe toolbar's "Download as CSV" button (Mouser's terms restrict redistribution).
    # Cosmetic only: the rows still reach the browser. Selector checked against Streamlit 1.66.0.
    st.markdown(
        "<style>"
        '[data-testid="stElementToolbarButton"]:has(button[aria-label^="Download as CSV"])'
        " { display: none; }"
        "</style>",
        unsafe_allow_html=True,
    )

    st.title("Datacenter Parts Lookup")
    st.caption("PDUs, racks and cables from the Mouser catalog, synced every 12 hours.")

    freshness_banner()

    pdu_tab, rack_tab, cable_tab = st.tabs(["PDUs", "Racks", "Cables"])
    with pdu_tab:
        pdu_view()
    with rack_tab:
        rack_view()
    with cable_tab:
        cable_view()

    if SHOW_ASSISTANT:
        st.header("Assistant")
        if signed_in():
            if st.button("Sign out"):
                st.session_state["signed_in"] = False
                st.session_state["chat_history"] = []
                st.session_state.pop("agent_last", None)
                st.rerun()
            chat_tab, agent_tab = st.tabs(["Chat", "Agent"])
            with agent_tab:
                agent_view()
            with chat_tab:
                chat_view()

    with st.expander("About this site"):
        st.markdown(
            "- **Data:** part data from [Mouser Electronics](https://www.mouser.com), "
            "used with attribution. Each part links to its Mouser product page.\n"
            "- **Updates:** synced from the Mouser API every 12 hours by GitHub Actions. "
            "Stock and lead time are as of each part's *data as of* time, not live.\n"
            "- **Purpose:** a student project for BSAD 6153 AI Implementations at Newman University. "
            "It is not a store and not a recommendation. Stated ratings are the unit's rating, "
            "often its input, not per-circuit; check the datasheet.\n"
            "- **Hosting:** on Render's free tier the site sleeps when idle, "
            "so the first visit can take about a minute to wake."
        )


if __name__ == "__main__":
    main()
