import json
import logging

import redis

import config
from src.domain.models import Song
from src.ports.queue import JobQueuePort

logger = logging.getLogger(__name__)


class RedisJobQueueAdapter(JobQueuePort):
    """
    Concrete implementation of the JobQueuePort.
    Responsible for translating domain entities into specific JSON payloads
    and dispatching them to the Redis message broker for background AI processing.
    """

    def __init__(self, redis_url: str, queue_name: str = "vs_processing_queue"):
        self.queue_name = queue_name
        try:
            # decode_responses=True ensures strings are returned instead of bytes, simplifying JSON operations
            self.client = redis.from_url(redis_url, decode_responses=True)

            # Eager fail: Force a network roundtrip to guarantee the broker is actually reachable
            self.client.ping()
            logger.info("Redis connection successfully established.")

        except redis.RedisError as e:
            # We log as critical but allow the application to proceed.
            # This enables graceful degradation: the bot can still serve chords/PDFs even if the VS queue is down.
            logger.critical(
                f"Failed to initialize Redis client. VS generation will be unavailable: {e}"
            )
            self.client = None

    def enqueue_vs_generation(self, song: Song) -> bool:
        """Translates the 'Song' domain model into the exact JSON payload expected by the GPU Worker."""

        if not self.client:
            logger.error(
                "Attempted to enqueue VS task, but the Redis client is uninitialized."
            )
            return False

        # 1. Resolve Infrastructure Routing
        target_category = song.category or "vs"
        message_thread_id = config.get_topic_thread_id(target_category)

        # Standardize the display name for worker logs and Telegram UI feedback
        music_info = f"{song.artist} - {song.title}" if song.artist else song.title

        # 2. Construct Payload
        # This dictionary strictly adheres to the inter-service contract expected by the Python Demucs worker.
        task_payload = {
            "task_type": "demucs_vs_generation",
            "file_id": song.audio.platform_cache_id,
            "chat_id": config.CHAT_ID,
            "message_thread_id": message_thread_id,
            "music_info": music_info,
            # Dynamically extract the text metadata populated during the Use Case execution
            "chord_chart": song.chord.metadata_text or "",
        }

        try:
            json_data = json.dumps(task_payload)

            # RPUSH adds the element to the tail of the list, enforcing standard FIFO queue behavior
            self.client.rpush(self.queue_name, json_data)

            logger.info(
                f"VS generation task successfully published to Redis queue: '{music_info}'"
            )
            return True

        except redis.RedisError as e:
            logger.error(f"Redis network failure during task enqueue: {e}")
            return False

        except Exception as e:
            logger.error(
                f"Unexpected error formatting or pushing task payload: {e}",
                exc_info=True,
            )
            return False
