-- db/roles.sql: who may do what in the database.
--
-- NEVER PUT A PASSWORD IN THIS FILE. It is committed to GitHub.
-- Run this after db/schema.sql, in the Supabase SQL editor, as the owner.
-- Then set the password separately, in the SQL editor only:
--     alter role app_reader with password '...';
-- Put the connection string in .env as APP_DATABASE_URL (never in this repo).

-- Week 2/3: read-only role for the website, chatbot, status script, and golden-question checker.
-- Created only if missing, so the file can be run again safely.
do $$
begin
    if not exists (select from pg_roles where rolname = 'app_reader') then
        create role app_reader login;
    end if;
end
$$;

grant usage on schema public to app_reader;

grant select on
    manufacturers, search_keywords, parts, price_breaks,
    part_attributes, part_on_order, part_search_hits
to app_reader;

-- sync_runs is added to schema.sql in Week 3. This grant runs only once the table exists,
-- so the file works both before and after that migration.
do $$
begin
    if to_regclass('public.sync_runs') is not null then
        grant select on sync_runs to app_reader;
    end if;
end
$$;

-- Week 6 (Milestone 6): the agent's own role. Set its password separately, in the SQL editor:
--     alter role agent_writer with password '...';
-- and put its connection string in .env as AGENT_DATABASE_URL (never in this repo).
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
-- Needs the Week 6 tables (db/schema.sql or db/migrations/m6_agent.sql) to exist first.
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
