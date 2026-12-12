"""Reading agent runs and proposals, and the website's one write: accept or reject (Milestone 6).

Both connect as app_reader (APP_DATABASE_URL), never as the owner and never as agent_writer.

  * list_proposals() and list_runs() use a READ ONLY session, like the rest of the site.
  * review_proposal() is the ONLY place the website writes. Its session is not read-only, but the
    role can change nothing except agent_proposals.status, reviewed_at and reviewer_note
    (db/roles.sql, column-level grant). The SQL is fixed; every value is a %s parameter.
"""

import os

import psycopg

from limits import AGENT_MAX_NOTE_CHARS

DECISIONS = ("accepted", "rejected")
LIST_LIMIT = 20


def _app_url():
    url = os.environ.get("APP_DATABASE_URL", "").strip()
    if not url:
        raise RuntimeError("APP_DATABASE_URL is not set")
    return url


def _fetch(sql, params):
    with psycopg.connect(_app_url(), connect_timeout=10) as conn:
        conn.read_only = True
        cur = conn.execute(sql, params)
        columns = [c.name for c in cur.description]
        return [dict(zip(columns, row)) for row in cur.fetchall()]


def list_proposals(limit=LIST_LIMIT):
    """Newest proposals first, each with its run's status, goal and trace."""
    return _fetch(
        """
        select pr.proposal_id, pr.run_id, pr.created_at, pr.status, pr.content, pr.evidence,
               pr.reviewed_at, pr.reviewer_note,
               r.goal, r.status as run_status, r.steps, r.tokens_in, r.tokens_out, r.cost_usd,
               r.started_at, r.finished_at
        from agent_proposals pr
        join agent_runs r using (run_id)
        order by pr.proposal_id desc
        limit %s
        """,
        (limit,),
    )


def list_runs(limit=LIST_LIMIT):
    """Newest agent runs first, including those that saved no proposal (declined, stopped...)."""
    return _fetch(
        """
        select r.run_id, r.started_at, r.finished_at, r.status, r.goal, r.steps,
               r.tokens_in, r.tokens_out, r.cost_usd,
               (select min(pr.proposal_id) from agent_proposals pr
                where pr.run_id = r.run_id) as proposal_id
        from agent_runs r
        order by r.run_id desc
        limit %s
        """,
        (limit,),
    )


def review_proposal(proposal_id, decision, note):
    """Accept or reject one pending proposal. Returns True if it changed, False if it was not
    pending (already reviewed, or no such proposal). Raises ValueError on a bad input."""
    if isinstance(proposal_id, bool) or not isinstance(proposal_id, int) or proposal_id < 1:
        raise ValueError("proposal_id must be a positive whole number")
    if decision not in DECISIONS:
        raise ValueError("decision must be 'accepted' or 'rejected'")
    note = (note or "").strip() or None
    if note is not None and len(note) > AGENT_MAX_NOTE_CHARS:
        raise ValueError(f"the note must be at most {AGENT_MAX_NOTE_CHARS} characters")
    # Not read-only: this is the site's one write. The role allows only these three columns.
    with psycopg.connect(_app_url(), connect_timeout=10) as conn:
        row = conn.execute(
            """
            update agent_proposals
            set status = %s, reviewed_at = now(), reviewer_note = %s
            where proposal_id = %s and status = 'pending'
            returning proposal_id
            """,
            (decision, note, proposal_id),
        ).fetchone()
    return row is not None
