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
