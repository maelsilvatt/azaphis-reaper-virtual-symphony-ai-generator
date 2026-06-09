import logging
import os
import sys

import redis
import telebot
from dotenv import load_dotenv

# 1. Environment Initialization
load_dotenv()

# 2. Logging Configuration
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - WORKER - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


def _get_required_env(key: str) -> str:
    """
    Fetches an environment variable and fails fast if it is missing.
    Prevents the worker from booting in an invalid state.
    """
    value = os.getenv(key)
    if not value:
        logger.critical(
            f"Fatal Error: The required environment variable '{key}' is missing."
        )
        sys.exit(1)
    return value


# 3. Application Constants
BOT_TOKEN = _get_required_env("BOT_TOKEN")
REDIS_URL = _get_required_env("REDIS_URL")
QUEUE_NAME = "vs_processing_queue"

# 4. Global Client Instantiation
bot = telebot.TeleBot(BOT_TOKEN)

try:
    # decode_responses=True automatically decodes byte payloads to strings,
    # simplifying downstream JSON deserialization when popping jobs from the queue.
    redis_client = redis.from_url(
        url=REDIS_URL,
        decode_responses=True,
        health_check_interval=30,
        retry_on_timeout=True,
        socket_timeout=60,
    )

    # Eager fail practice: Force a network roundtrip to ensure the broker is actually
    # reachable before the worker enters its infinite polling loop.
    redis_client.ping()
    logger.info("Redis connection successfully established.")

except redis.RedisError as e:
    logger.critical(f"Failed to connect to the Redis broker: {e}", exc_info=True)
    sys.exit(1)
