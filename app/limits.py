"""Chatbot limits and friendly messages, in one place (Milestone 5, Part A).

Every limit the chatbot enforces in code lives here, so a reviewer can check them in one file.
The app (app/streamlit_app.py), the chatbot (app/chatbot.py), the tools (app/chat_tools.py)
and the eval runner (evals/run_evals.py) all import these values; none of them repeats a number.
"""

import os

# --- Provider (Groq, OpenAI-compatible endpoint) ----------------------------------------------
# The key and model come from the server's environment only (.env locally, Render's settings
# online). The key is never sent to the page, logged, or written to any file.
GROQ_BASE_URL = "https://api.groq.com/openai/v1"
DEFAULT_LLM_MODEL = "openai/gpt-oss-120b"  # on this Groq account; llama-3.3-70b-versatile returned model_not_found
PROVIDER_TIMEOUT_SECONDS = 30

# --- Spending and size limits -----------------------------------------------------------------
MAX_TOKENS = 1500               # cap on each model response (gpt-oss counts its reasoning here; 600 cut off a 17-row answer)
REASONING_EFFORT = "low"        # gpt-oss models only: keeps reasoning short so the answer fits
MAX_MESSAGES_PER_SESSION = 20   # questions one browser session may ask
MAX_QUESTION_CHARS = 1000       # longer questions are refused before the model is called
MAX_TOOL_ROUNDS = 4             # model calls that may ask for tools before the loop stops
FORCE_TOOL_FIRST = True         # M6 fix: if the model answers before any data lookup, code reminds it once to look
MAX_HISTORY_MESSAGES = 6        # earlier chat turns sent with a new question (bounds tokens)
MAX_TOOL_ROWS = 50              # most rows any tool returns
MAX_DESCRIPTION_CHARS = 120     # part descriptions are trimmed to this in tool results
TEMPERATURE = 0                 # same question, same answer, as far as the provider allows

# Free tier: no charge. Tokens are still counted and recorded. To price a paid model,
# set these to its published per-million-token prices (check the provider's pricing page).
PRICE_INPUT_PER_MTOK = 0.0
PRICE_OUTPUT_PER_MTOK = 0.0

# --- Data freshness ---------------------------------------------------------------------------
# Milestone 3 guarantee: 12-hour sync schedule plus 1 hour for GitHub delays.
FRESHNESS_HOURS = float(os.environ.get("FRESHNESS_HOURS", "13"))

# --- Friendly messages (never exception text) -------------------------------------------------
EMPTY_QUESTION_MESSAGE = "Please type a question about PDUs, racks or cables."
TOO_LONG_MESSAGE = (
    f"That question is too long. Please keep it under {MAX_QUESTION_CHARS:,} characters."
)
SESSION_LIMIT_MESSAGE = (
    f"You've reached the limit of {MAX_MESSAGES_PER_SESSION} questions for this session. "
    "Thanks for trying the assistant."
)
TOOL_ROUNDS_MESSAGE = (
    "I couldn't finish looking that up within my step limit. Please ask a narrower question, "
    "for example one part type or one rating."
)
LENGTH_LIMIT_MESSAGE = (
    "My answer hit the length limit and was cut off. Please ask a narrower question."
)
RATE_LIMIT_MESSAGE = (
    "The assistant is busy right now (the free AI service's rate limit was reached). "
    "Please wait a minute and try again."
)
PROVIDER_ERROR_MESSAGE = "The assistant is unavailable right now. Please try again in a minute."
NOT_CONFIGURED_MESSAGE = "The assistant isn't set up yet."
LOOKUP_NUDGE = (
    "Before you answer, call the data tool that fits the question and answer only from its rows. "
    "If no tool fits, say the data does not answer it."
)

# --- Agent (Milestone 6) ----------------------------------------------------------------------
# Every limit the agent (app/agent.py) enforces in code. The loop checks them itself, whatever
# the model asks for. A "step" is one model call; each step may run a few tools.
AGENT_MAX_STEPS = 8                 # model calls per run
AGENT_MAX_COST_USD = 0.10           # per run, priced with PRICE_INPUT/OUTPUT_PER_MTOK above
AGENT_MAX_TOKENS_PER_RUN = 60_000   # input + output per run; the stand-in for cost on the free tier ($0)
AGENT_TIMEOUT_SECONDS = 60          # wall clock per run, including tool and database time
AGENT_MAX_TOOL_CALLS_PER_STEP = 4   # extra tool calls in one step are refused, not run
AGENT_MAX_RESPONSE_TOKENS = 2500    # cap on each model response (the proposal JSON needs room)
AGENT_MAX_ROWS_TO_MODEL = 8         # rows of each tool result the agent sees (saves tokens)
AGENT_MAX_GOAL_CHARS = 2000         # parts list length
AGENT_MAX_GOAL_LINES = 15           # parts list lines
AGENT_MAX_PROPOSAL_LINES = 20       # lines in one proposal
AGENT_MAX_QUANTITY = 10_000         # per line
AGENT_MAX_CONTENT_CHARS = 2000      # the agent's summary for the reviewer
AGENT_RATE_LIMIT_RETRIES = 2        # waits after HTTP 429 inside one run (only if the wait fits the time limit)
AGENT_RATE_LIMIT_DEFAULT_WAIT = 10  # seconds, when the provider sends no Retry-After
AGENT_RATE_LIMIT_MAX_WAIT = 20      # seconds, longest single wait
AGENT_MAX_RUNS_PER_SESSION = 5      # agent runs one signed-in browser session may start
AGENT_MAX_NOTE_CHARS = 1000         # reviewer note (matches the database CHECK)

AGENT_NOT_CONFIGURED_MESSAGE = (
    "The agent isn't set up yet: its database role (AGENT_DATABASE_URL) is not configured. "
    "The lookups and the assistant still work."
)
AGENT_EMPTY_GOAL_MESSAGE = "Please enter a parts list, one item per line, for example '4 x RS1215-20'."
AGENT_GOAL_TOO_LONG_MESSAGE = (
    f"That parts list is too long. Please keep it under {AGENT_MAX_GOAL_CHARS:,} characters "
    f"and {AGENT_MAX_GOAL_LINES} lines."
)
AGENT_SESSION_LIMIT_MESSAGE = (
    f"You've reached the limit of {AGENT_MAX_RUNS_PER_SESSION} agent runs for this session."
)
AGENT_STALE_MESSAGE = (
    "Stopped before proposing anything: the parts data is older than the {hours:g}-hour freshness "
    "limit (last successful sync {last}). Run the sync, then try again."
)
AGENT_STOPPED_MESSAGE = (
    "The agent stopped at its {limit} limit before finishing, so nothing was proposed. "
    "Try a shorter parts list."
)
AGENT_FAILED_MESSAGE = "The agent couldn't finish this run. Nothing was proposed. Please try again in a minute."
