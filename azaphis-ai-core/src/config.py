import logging
import os
from pathlib import Path

from dotenv import load_dotenv

logger = logging.getLogger(__name__)

# Load environment variables. Prioritizes the containerized path if it exists.
dotenv_path = Path("/app/.env")
if dotenv_path.exists():
    load_dotenv(dotenv_path=dotenv_path)
else:
    load_dotenv()


def _get_required_env(key: str) -> str:
    """Fetches an environment variable and fails fast if it is missing."""
    value = os.getenv(key)
    if not value:
        error_msg = (
            f"CRITICAL ERROR: The required environment variable '{key}' is missing."
        )
        logger.critical(error_msg)
        raise ValueError(error_msg)
    return value


def _parse_thread_id(env_var_name: str) -> int | None:
    """Safely extracts and casts a Telegram Thread ID from environment variables."""
    value = os.getenv(env_var_name)
    if value:
        try:
            return int(value)
        except ValueError:
            logger.warning(
                f"Invalid integer format for thread ID in '{env_var_name}': {value}. "
                "Ignoring this channel routing mapping."
            )
            return None
    return None


# 1. Critical Telegram Credentials
BOT_TOKEN = _get_required_env("BOT_TOKEN")

_raw_chat_id = _get_required_env("CHAT_ID")
try:
    CHAT_ID = int(_raw_chat_id)
except ValueError:
    # Retain as string to support Telegram @channelname formats
    CHAT_ID = _raw_chat_id


# 2. Database & Cache Configuration
TURSO_URL = _get_required_env("TURSO_URL")
TURSO_TOKEN = _get_required_env("TURSO_TOKEN")

REDIS_URL = os.getenv("REDIS_URL")
if not REDIS_URL:
    # Non-critical dependency; degrade gracefully instead of crashing
    logger.warning(
        "REDIS_URL not found in environment. Backing track (VS) generation will be disabled."
    )


# Reads platforms and filters dynamically from .env to keep the codebase 100% brand-free
SUPPORTED_DOMAINS = "example.com", "generic-chords.com", "localhost", "127.0.0.1"

_raw_keywords = os.getenv("IGNORE_CHORD_KEYWORDS", "copyright,all rights reserved")
IGNORE_CHORD_KEYWORDS = [k.strip() for k in _raw_keywords.split(",") if k.strip()]

# 4. Topic Routing Mapping
# Maps generic channel categories to their respective Telegram Thread IDs.
_RAW_CHANNEL_MAP = {
    "pop": _parse_thread_id("TOPIC_POP"),
    "rock": _parse_thread_id("TOPIC_ROCK"),
    "acoustic": _parse_thread_id("TOPIC_ACOUSTIC"),
    "setlists": _parse_thread_id("TOPIC_SETLISTS"),
    "vs": _parse_thread_id("TOPIC_VS"),
}

# Filters out unconfigured topics to keep memory footprints small and predictable
CHANNEL_MAP = {
    channel: thread_id
    for channel, thread_id in _RAW_CHANNEL_MAP.items()
    if thread_id is not None
}


def get_topic_thread_id(channel_name: str) -> int | None:
    """
    Retrieves the Telegram thread ID associated with a specific channel category.
    Returns None if the channel is not mapped or unconfigured.
    """
    if not channel_name:
        return None

    return CHANNEL_MAP.get(channel_name.lower())
