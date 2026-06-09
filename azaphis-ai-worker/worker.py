import json
import time

from redis.exceptions import ConnectionError as RedisConnectionError

from config import QUEUE_NAME, logger, redis_client
from pipeline.pipeline_service import process_vs_task


def _handle_task(payload_json: str) -> None:
    """
    Safely parses the incoming JSON payload and routes it to the appropriate service handler.
    """
    try:
        payload = json.loads(payload_json)
        task_type = payload.get("task_type")

        if task_type == "demucs_vs_generation":
            logger.info(
                "Received VS generation task. Dispatching to pipeline orchestrator..."
            )
            process_vs_task(payload)
        else:
            # Drop the task and log a warning if the contract is violated
            logger.warning(f"Unknown or missing 'task_type' in payload: {task_type}")

    except json.JSONDecodeError as e:
        logger.error(f"Malformed JSON payload received. Dropping task. Error: {e}")
    except Exception as e:
        logger.error(f"Failed to execute task payload: {e}", exc_info=True)


def start_listener() -> None:
    """
    Starts the infinite polling loop, listening for incoming background jobs on the Redis broker.
    Utilizes BLPOP for blocking, resource-efficient queue consumption.
    """
    logger.info(f"Worker node initialized. Listening to queue: '{QUEUE_NAME}'...")

    while True:
        try:
            # BLPOP blocks the connection until an item is available or the timeout is reached.
            # A 30-second timeout ensures the connection is kept alive and occasionally yields.
            result = redis_client.blpop(QUEUE_NAME, timeout=30)

            if result:
                # result is a tuple: (queue_name, popped_value)
                _, payload_json = result
                _handle_task(payload_json)

        except RedisConnectionError as ce:
            logger.warning(
                f"Redis connection dropped: {ce}. Attempting reconnection in 5 seconds..."
            )
            time.sleep(5)

        except KeyboardInterrupt:
            logger.info("Worker node gracefully terminated by user interrupt (SIGINT).")
            break

        except Exception as e:
            logger.error(
                f"Unexpected fatal error in the main polling loop: {e}", exc_info=True
            )
            # Brief pause to prevent rapid log flooding in case of a catastrophic continuous failure
            time.sleep(2)


if __name__ == "__main__":
    start_listener()
