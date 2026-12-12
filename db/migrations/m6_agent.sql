-- db/migrations/m6_agent.sql: Milestone 6 (agent) tables, role and grants.
--
-- NEVER PUT A PASSWORD IN THIS FILE. It is committed to GitHub.
-- Run it once in the Supabase SQL editor, as the owner (the editor's default role).
-- It is safe to run again: every statement checks before it creates.
-- It creates no data, drops nothing and changes no existing table.
--
-- After it runs, set the agent's password separately, in the SQL editor only:
--     alter role agent_writer with password '...';
-- and put the agent's connection string in .env (and Render) as AGENT_DATABASE_URL.
--
-- The same statements are in db/schema.sql (tables) and db/roles.sql (role and grants),
-- so a fresh database built from those two files ends up the same.

begin;

-- ---------------------------------------------------------------------------
-- Tables
-- ---------------------------------------------------------------------------

-- One run of the agent (app/agent.py). Written by agent_writer; read by the website.
create table if not exists agent_runs (
    run_id      bigint generated always as identity primary key,
    started_at  timestamptz not null default now(),
    finished_at timestamptz,
    -- running: in progress; proposed: a proposal was saved; declined: nothing to propose
    -- (stale data, or every line declined); auto_rejected: code found a cited part that does
    -- not exist, so nothing was saved; stopped: a step, cost, token or time limit was hit;
    -- failed: provider, database or setup error.
    status      text not null default 'running'
                check (status in ('running', 'proposed', 'declined', 'auto_rejected',
                                  'stopped', 'failed')),
    goal        text not null check (btrim(goal) <> '' and length(goal) <= 4000),
    steps       jsonb not null default '[]'::jsonb check (jsonb_typeof(steps) = 'array'),
    tokens_in   integer not null default 0 check (tokens_in >= 0),
    tokens_out  integer not null default 0 check (tokens_out >= 0),
    cost_usd    numeric(10,6) not null default 0 check (cost_usd >= 0),
    check (finished_at is null or finished_at >= started_at)
);

-- One proposed order, waiting for a person to accept or reject it.
-- agent_writer may insert only run_id, content and evidence, so every new row starts 'pending'.
-- Only the website (app_reader) may change status, reviewed_at and reviewer_note.
create table if not exists agent_proposals (
    proposal_id   bigint generated always as identity primary key,
    run_id        bigint not null references agent_runs (run_id),
    created_at    timestamptz not null default now(),
    content       text not null check (btrim(content) <> ''),
    evidence      jsonb not null check (jsonb_typeof(evidence) = 'object'),
    status        text not null default 'pending'
                  check (status in ('pending', 'accepted', 'rejected')),
    reviewed_at   timestamptz,
    reviewer_note text check (reviewer_note is null or length(reviewer_note) <= 1000),
    -- A reviewed proposal has a review time; a pending one has none.
    check ((status = 'pending') = (reviewed_at is null))
);

create index if not exists agent_proposals_run_idx on agent_proposals (run_id);
create index if not exists agent_runs_started_idx on agent_runs (started_at desc);

-- ---------------------------------------------------------------------------
-- Role: agent_writer (created only if missing; LOGIN, no password here)
-- ---------------------------------------------------------------------------

do $$
begin
    if not exists (select from pg_roles where rolname = 'agent_writer') then
        create role agent_writer login;
    end if;
end
$$;

grant usage on schema public to agent_writer;

-- Read the data, the sync log and its own tables.
grant select on
    manufacturers, search_keywords, parts, price_breaks,
    part_attributes, part_on_order, part_search_hits,
    sync_runs, agent_runs, agent_proposals
to agent_writer;

-- Write its own run log.
grant insert, update on agent_runs to agent_writer;

-- Propose, never decide: only these three columns, so status always takes its default 'pending'.
grant insert (run_id, content, evidence) on agent_proposals to agent_writer;

-- No sequence grants are needed: identity columns draw their next value with the table's
-- INSERT privilege (checked on PostgreSQL 16).

-- ---------------------------------------------------------------------------
-- app_reader (the website): read the agent tables, and review proposals
-- ---------------------------------------------------------------------------

grant select on agent_runs, agent_proposals to app_reader;
grant update (status, reviewed_at, reviewer_note) on agent_proposals to app_reader;

-- Supabase's own API roles: Supabase may give anon and authenticated default rights on new
-- tables in public. Nobody should reach the agent tables through Supabase's Data API, so take
-- those rights away (skipped where the roles do not exist, for example on a local database).
do $$
begin
    if exists (select from pg_roles where rolname = 'anon') then
        revoke all on agent_runs, agent_proposals from anon;
    end if;
    if exists (select from pg_roles where rolname = 'authenticated') then
        revoke all on agent_runs, agent_proposals from authenticated;
    end if;
end
$$;

commit;

-- Check (read only): what each role may do on the agent tables.
-- select grantee, table_name, privilege_type
-- from information_schema.role_table_grants
-- where table_name in ('agent_runs', 'agent_proposals') order by 1, 2, 3;
-- select grantee, table_name, column_name, privilege_type
-- from information_schema.column_privileges
-- where table_name = 'agent_proposals' and grantee in ('agent_writer', 'app_reader') order by 1, 3, 4;
