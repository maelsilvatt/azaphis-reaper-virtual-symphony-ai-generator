import time
from pathlib import Path

from config import bot, logger


def send_status_message(chat_id: int, thread_id: int, text: str):
    """
    Dispatches asynchronous status updates to the user.

    Why HTML: Uses HTML parse mode instead of Markdown to prevent rendering
    crashes caused by arbitrary music titles containing reserved markdown
    characters (e.g., '_' or '*').
    """
    return bot.send_message(
        chat_id=chat_id,
        message_thread_id=thread_id,
        text=text,
        parse_mode="HTML",
    )


def send_error_message(chat_id: int, thread_id: int, text: str) -> None:
    """
    Dispatches error notifications to the user.
    Encapsulated in a broad try-except block to ensure failure here doesn't
    crash the upstream error handlers or the orchestrator.
    """
    try:
        bot.send_message(
            chat_id=chat_id,
            message_thread_id=thread_id,
            text=text,
            parse_mode="HTML",
        )
    except Exception as e:
        logger.error(
            f"Failed to dispatch error message to chat {chat_id}: {e}", exc_info=True
        )


def download_telegram_audio(file_id: str, destination_path: str) -> None:
    """Fetches the physical file payload from Telegram's servers using the cached file_id."""
    logger.info(f"Downloading audio payload from Telegram to: {destination_path}")

    try:
        file_info = bot.get_file(file_id)
        downloaded_bytes = bot.download_file(file_info.file_path)

        with open(destination_path, "wb") as local_file:
            local_file.write(downloaded_bytes)

    except Exception as e:
        logger.error(
            f"Failed to download file {file_id} from Telegram: {e}", exc_info=True
        )
        raise RuntimeError(f"Telegram API download failure: {e}") from e


def send_chunked_documents(
    chat_id: int, thread_id: int, music_info: str, generated_archives: list[str]
) -> None:
    """
    Iterates through the sliced 7z volumes and uploads them sequentially to the Telegram chat.
    """
    logger.info("Initiating chunked VS payload upload to Telegram...")
    total_chunks = len(generated_archives)

    for index, chunk_path in enumerate(generated_archives, start=1):
        chunk_name = Path(chunk_path).name
        logger.info(f"Uploading {chunk_name} ({index}/{total_chunks})...")

        with open(chunk_path, "rb") as file_part:
            # HTML tags are utilized to ensure safe rendering of arbitrary strings.
            caption_html = (
                f"🎧 <b>VS: {music_info}</b> (Parte {index}/{total_chunks})\n\n"
                f"💡 <i>Baixe todas as partes na mesma pasta e extraia a Parte 1 para juntar o VS.</i>"
            )

            bot.send_document(
                chat_id=chat_id,
                message_thread_id=thread_id,
                document=file_part,
                caption=caption_html,
                parse_mode="HTML",
                # Extended timeout (5 minutes) is critical here to prevent socket
                # disconnect errors during heavy 49MB multi-part uploads.
                timeout=300,
            )

        # Strategic pause to avoid triggering Telegram's API FloodWait limits (Rate Limiting)
        # when blasting multiple 50MB files consecutively.
        if index < total_chunks:
            time.sleep(1.5)


def delete_message(chat_id: int, message_id: int | None) -> None:
    """
    Idempotently removes a specific message.
    Typically used for cleaning up ephemeral UI loading states.
    """
    if not message_id:
        return

    try:
        bot.delete_message(chat_id, message_id)
    except Exception as e:
        logger.warning(
            f"Could not delete message {message_id} "
            f"(It may have expired or been manually deleted by the user): {e}"
        )
