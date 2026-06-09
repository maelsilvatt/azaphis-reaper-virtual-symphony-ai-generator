import asyncio
import logging
import sys
import threading
from typing import Dict, Any

import config
import telebot

# Use Cases
from src.use_cases.process_setlist import ProcessSetlistUseCase
from src.use_cases.process_song import ProcessSongUseCase

# Inbound Adapters
from src.adapters.inbound.http.health_adapter import start_health_check
from src.adapters.inbound.telegram_bot.handlers import (
    generate_setlist_handler,
    process_chord_link_handler,
)

# Outbound Adapters
from src.adapters.outbound.audio.audio_downloader import HttpAudioDownloaderAdapter
from src.adapters.outbound.chord_extractor.pdf_chord_extractor_adapter import (
    PdfChordExtractorAdapter,
)
from src.adapters.outbound.pdf.standard_pdf_adapter import SteinChordsPdfAdapter
from src.adapters.outbound.queue.redis_adapter import RedisJobQueueAdapter
from src.adapters.outbound.repository.turso_adapter import TursoDbAdapter
from src.adapters.outbound.scrapers.standard_chord_scraper_adapter import (
    ChordScraperAdapter,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


async def _initialize_dependencies() -> Dict[str, Any]:
    """
    Eagerly builds and verifies connections for outbound adapters to prevent
    the application from starting in an unhealthy state.
    """
    db_adapter = TursoDbAdapter(db_url=config.TURSO_URL, auth_token=config.TURSO_TOKEN)

    # Eager fail: Ensure data persistence layer is available before accepting traffic
    await db_adapter.run_self_test()
    await db_adapter.initialize_database()

    redis_url = getattr(config, "REDIS_URL", "redis://localhost:6379")
    queue_adapter = RedisJobQueueAdapter(redis_url=redis_url)

    process_song_use_case = ProcessSongUseCase(
        scraper=ChordScraperAdapter(),
        repository=db_adapter,
        queue=queue_adapter,
        audio_downloader=HttpAudioDownloaderAdapter(),
        pdf_generator=SteinChordsPdfAdapter(),
        chord_extractor=PdfChordExtractorAdapter(),
    )

    process_setlist_use_case = ProcessSetlistUseCase(repository=db_adapter)

    return {
        "process_song": process_song_use_case,
        "process_setlist": process_setlist_use_case,
    }


def _register_bot_handlers(bot: telebot.TeleBot, use_cases: Dict[str, Any]) -> None:
    """
    Binds Telegram events to their respective use cases.
    Separated from initialization to keep the core setup clean.
    """

    # We validate domains at the routing level to immediately drop unauthorized
    # or malformed URLs without invoking the core business logic.
    @bot.message_handler(
        func=lambda msg: msg.text
        and any(domain in msg.text for domain in config.SUPPORTED_DOMAINS)
    )
    def handle_chord_link(message: telebot.types.Message) -> None:
        process_chord_link_handler(bot, message, use_cases["process_song"])

    @bot.message_handler(commands=["setlist"])
    def handle_setlist_command(message: telebot.types.Message) -> None:
        generate_setlist_handler(bot, message, use_cases["process_setlist"])


async def run_async_core() -> None:
    try:
        logger.info("Async event loop active. Initializing infrastructure...")

        use_cases = await _initialize_dependencies()
        bot = telebot.TeleBot(config.BOT_TOKEN)

        _register_bot_handlers(bot, use_cases)

        logger.info("Core service ready. Listening for Telegram events.")

        # telebot is inherently synchronous. We spawn it in a daemon thread so it
        # doesn't block the main asyncio loop, allowing asynchronous DB/Queue I/O to run concurrently.
        bot_thread = threading.Thread(target=bot.infinity_polling, daemon=True)
        bot_thread.start()

        # Suspends the async loop indefinitely without consuming CPU cycles (avoids busy-waiting),
        # keeping the process alive while background threads handle incoming traffic.
        await asyncio.Event().wait()

    except Exception as e:
        logger.critical(f"Unrecoverable error in the async core: {e}", exc_info=True)
        raise


def bootstrap() -> None:
    logger.info("Starting Azaphis-AI-Core bootstrap process...")

    try:
        # Offloaded to a background thread inside the adapter to unblock the main async event loop startup
        start_health_check(port=7860)
        asyncio.run(run_async_core())

    except Exception as e:
        logger.critical(f"Catastrophic bootstrap failure: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    bootstrap()
