# Peer Review (Milestone 4)

## My review of Onur Akyol's PR
- PR: https://github.com/OnurAkyol68/bsad6153-akyol/pull/6
- My posted review (12-03-2026): https://github.com/OnurAkyol68/bsad6153-akyol/pull/6#pullrequestreview-6166576386
- AI first pass: Claude (read only), 11-30-2026, on head `4be1669`, focused on secrets, SQL parameters, read-only access, whether the numbers are right, and error handling. Rechecked on his latest head `0c01101` before posting.

### The AI's comments and my verdicts

| # | AI comment | My verdict | Why |
|---|---|---|---|
| 1 | Top scorers group by `p.short_name`, not `player_id` (app/streamlit_app.py:119) | Valid | Two different people get merged into the same row. Use the player ID or another unique identifier. |
| 2 | Next matchday uses inner joins to `standings` (lines 160–161) | Valid | You need a left join so matches without a standings row still show. |
| 3 | Sync runs every 6 hours but the warning fires at 24 hours | Unimportant | His spec justifies it. |
| 4 | No secrets found in the diff | Valid | |
| 5 | All visitor input is parameterized | Valid | Parameters are what stop SQL injection. |
| 6 | Connects only as `APP_DATABASE_URL`, no writes; errors hidden | Valid | Same two rules my app follows. |
| 7 | `team_options()` fails silently (line 196) | Valid | It needs an error message, or a fix so it doesn't fail without telling anybody. |
| 8 | Code tour claim 11 says lines 79–101; the function ends at 100 | Valid | His line numbers are wrong. Still off by one on his latest push. |

### What the AI missed (mine)
`CURRENT_SEASON = 2026` is hardcoded (line 190). When the season rolls over, the site keeps showing the 2026/27
season with no warning until someone edits the code. I suggested reading the latest season from his matches table
or making it an environment setting.

### Comments I posted
Five inline comments plus a summary: four "AI found, I agree" (comments 1, 2, 7, 8) and one of my own (the season).

## Onur's review of my PR, and what I did
- My PR: https://github.com/SmrtAss911/bsad6153-huie/pull/9 (Onur's review, 12-02-2026)

| # | Onur's comment | What I did |
|---|---|---|
| 1 | Template "Week 2/3/5" messages visible to public visitors | Fixed in `394ef72`: visitors see "Data is not available right now."; setup hints go to the server log; the Assistant section is hidden until Milestone 5. |
| 2 | "No rating" count included out-of-stock power strips, unlike the in-stock question | Fixed in `394ef72`: the box now reads "X of Y in-stock power strips state no amp rating". |
| 3 | Make the connection itself read-only as a second layer | Fixed in `394ef72`: `conn.read_only = True` in `_connect()`. |
| 4 | Website URL still a placeholder | Fixed: README has https://bsad6153-project-hp0v.onrender.com and how it was deployed. |
