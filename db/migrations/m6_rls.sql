-- db/migrations/m6_rls.sql: row-level security policies for the Milestone 6 agent tables.
-- Supabase turned on row-level security (RLS) for the new tables, so even with the right grants
-- every row was refused ("new row violates row-level security policy for table agent_runs").
-- These policies keep RLS on and allow exactly what the grants in m6_agent.sql allow.
-- The grants still decide WHICH columns and actions each role may use; the policies decide WHICH rows.
-- Safe to run again. Run in the Supabase SQL editor as the owner. No passwords here.

begin;

alter table agent_runs      enable row level security;
alter table agent_proposals enable row level security;

-- agent_runs: the agent creates and updates its own runs; the website reads them.
drop policy if exists agent_runs_agent_writer on agent_runs;
create policy agent_runs_agent_writer on agent_runs
    for all to agent_writer using (true) with check (true);

drop policy if exists agent_runs_app_reader_read on agent_runs;
create policy agent_runs_app_reader_read on agent_runs
    for select to app_reader using (true);

-- agent_proposals: both roles may read.
drop policy if exists agent_proposals_read on agent_proposals;
create policy agent_proposals_read on agent_proposals
    for select to agent_writer, app_reader using (true);

-- The agent may only insert proposals that are still pending (a second layer under the column grant).
drop policy if exists agent_proposals_agent_insert on agent_proposals;
create policy agent_proposals_agent_insert on agent_proposals
    for insert to agent_writer with check (status = 'pending');

-- Only the website (app_reader, after sign-in) may review; the column grant limits it to
-- status, reviewed_at and reviewer_note.
drop policy if exists agent_proposals_app_reader_review on agent_proposals;
create policy agent_proposals_app_reader_review on agent_proposals
    for update to app_reader using (true) with check (status in ('pending', 'accepted', 'rejected'));

commit;

-- Check (read only): the policies now on the agent tables.
select tablename, policyname, cmd, roles from pg_policies
where tablename in ('agent_runs', 'agent_proposals') order by tablename, policyname;
