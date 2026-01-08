"""
Cursor Agent Gateway Configuration
"""

# Server settings
HOST = "0.0.0.0"
PORT = 3020

# Cursor CLI path
CURSOR_CLI = "cursor"

# Available models from cursor agent
AVAILABLE_MODELS = [
    "composer-1",
    "auto",
    "sonnet-4.5",
    "sonnet-4.5-thinking",
    "opus-4.5",
    "opus-4.5-thinking",
    "gemini-3-pro",
    "gemini-3-flash",
    "gpt-5.2",
    "gpt-5.1",
    "gpt-5.2-high",
    "gpt-5.1-high",
    "gpt-5.1-codex",
    "gpt-5.1-codex-high",
    "gpt-5.1-codex-max",
    "gpt-5.1-codex-max-high",
    "opus-4.1",
    "grok",
]

# Default model
DEFAULT_MODEL = "sonnet-4.5"

# Request timeout (seconds)
TIMEOUT = 120
