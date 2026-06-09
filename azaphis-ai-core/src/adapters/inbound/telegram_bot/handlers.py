import html
import io
import logging
import os
import re
from dataclasses import dataclass
from typing import Optional, Tuple, Any

import telebot
from telebot import types

import config
from src.use_cases.process_setlist import ProcessSetlistUseCase, SongNotFoundError
from src.use_cases.process_song import ProcessSongUseCase

logger = logging.getLogger(__name__)

# --- Constants ---
MAX_TELEGRAM_CAPTION_LENGTH = 1024

SETLIST_HELP_MESSAGE = (
    "📋 **HOW TO BUILD YOUR SETLIST**\n\n"
    "Send me a message containing the command, the event day, and the songs. Example:\n\n"
    "`/setlist Saturday`\n"
    "**Group A:** Song 1, Song 2\n"
    "**Group B:** Song 3"
)

MISSING_CHANNEL_ERROR = (
    "❌ Command Error: The `--channel` directive is required!\n\n"
    "Usage:\n"
    "`https://example.com/chord-link --channel pop`\n\n"
    "💡 If you only want the **backing track** (without saving to the database), use:\n"
    "`https://example.com/chord-link --vs`"
)


@dataclass
class SongRequestPayload:
    """Encapsulates the parsed arguments from a Telegram command message."""

    raw_url: str
    display_url: str
    playwright_url: str
    target_channel: Optional[str]
    requested_key: Optional[str]
    is_vs_only: bool


# --- Helper Functions ---


def _parse_song_request(text: str) -> Optional[SongRequestPayload]:
    """
    Extracts CLI-style arguments and URLs from the raw message text.
    Abstracting this keeps the main handler free of regex boilerplate.
    """
    url_match = re.search(r"(https?://[^\s]+)", text)
    if not url_match:
        return None

    raw_url = url_match.group(1).rstrip("/")
    display_url = raw_url

    # Allows Playwright running in a Docker container to reach the frontend host,
    # while preserving the query parameters required for internal routing.
    # External URLs (like CifraClub) are stripped of tracking query params.
    if "localhost:8080" in raw_url:
        playwright_url = raw_url.replace("localhost:8080", "stein-chords-frontend:8080")
    else:
        playwright_url = raw_url.split("?")[0].split("#")[0]

    channel_match = re.search(r"--channel\s+([a-zA-Z]+)", text)
    key_match = re.search(r"--key\s+([a-zA-Z0-9#b\-\+]+)", text)
    vs_match = re.search(r"--vs", text)

    return SongRequestPayload(
        raw_url=raw_url,
        display_url=display_url,
        playwright_url=playwright_url,
        target_channel=channel_match.group(1).lower() if channel_match else None,
        requested_key=key_match.group(1) if key_match else None,
        is_vs_only=bool(vs_match),
    )


def _get_file_stream(content: Any, default_name: str) -> Optional[io.IOBase]:
    """Uniformly handles converting memory bytes or disk paths into a readable stream."""
    if isinstance(content, bytes):
        stream = io.BytesIO(content)
        stream.name = default_name
        return stream
    if isinstance(content, str) and os.path.exists(content):
        return open(content, "rb")
    return None


def _truncate_caption(
    caption: str, max_length: int = MAX_TELEGRAM_CAPTION_LENGTH
) -> str:
    """Ensures Telegram's strict caption length limits are respected."""
    return caption if len(caption) <= max_length else caption[: max_length - 4] + "..."


def _build_setlist_message_content(setlist_result: dict) -> Tuple[str, bool]:
    """
    Constructs the setlist Markdown payload.
    Returns the formatted string and a boolean indicating if any songs were found.
    """
    meta = setlist_result["metadata"]
    lines = [f"📋 **SETLIST | {meta['service_day']} ({meta['date']})** 📋\n"]
    has_content = False

    for category_key, block in setlist_result["categories"].items():
        if not block["songs"]:
            continue

        has_content = True
        lines.append(f"\n{block['title']}\n")

        for song in block["songs"]:
            link = song.sharing_link if song.sharing_link else "#"
            lines.append(f"• [{song.title}]({link})")

    if has_content:
        lines.append(
            "\n💡 Team, please review the materials in the corresponding topics!"
        )

    return "\n".join(lines), has_content


# --- Core Sending Logic ---


def _send_pdf(
    bot: telebot.TeleBot,
    target_thread_id: int,
    song: Any,
    base_url: str,
    is_transposed: bool,
) -> Optional[types.Message]:
    """Formats the HTML caption and publishes the PDF document to the designated topic."""
    if not song.chord.content:
        return None

    safe_title = html.escape(
        f"{song.artist} - {song.title}" if song.artist else song.title
    )
    safe_key = html.escape(song.key)
    safe_url = html.escape(base_url)

    transposed_badge = " <b>(Transposed)</b>\n\n" if is_transposed else "\n\n"
    caption = (
        f"Song: {safe_title}\nKey: {safe_key}{transposed_badge}🔗 Link: {safe_url}\n"
    )

    valid_url_flags = (None, "", "Não encontrado", "Not found")
    if song.audio.source_url and song.audio.source_url not in valid_url_flags:
        caption += f"🎥 Reference Video: {html.escape(song.audio.source_url)}\n"

    pdf_file = _get_file_stream(song.chord.content, f"{safe_title} - Chords.pdf")
    if not pdf_file:
        return None

    try:
        return bot.send_document(
            chat_id=config.CHAT_ID,
            message_thread_id=target_thread_id,
            document=pdf_file,
            caption=_truncate_caption(caption),
            parse_mode="HTML",
        )
    finally:
        if hasattr(pdf_file, "close"):
            pdf_file.close()


def _send_audio(
    bot: telebot.TeleBot, target_thread_id: int, song: Any, is_vs_only: bool
) -> None:
    """Publishes the reference audio file and stores the Telegram cache ID for future use."""
    if not song.audio.content:
        return

    audio_file = _get_file_stream(song.audio.content, f"{song.title}.mp3")
    if not audio_file:
        return

    performer_label = (
        "Media Engine (VS Reference)" if is_vs_only else "Media Engine (Reference)"
    )

    try:
        sent_audio_msg = bot.send_audio(
            chat_id=config.CHAT_ID,
            message_thread_id=target_thread_id,
            audio=audio_file,
            title=song.title,
            performer=performer_label,
        )

        if sent_audio_msg and sent_audio_msg.audio:
            song.audio.platform_cache_id = sent_audio_msg.audio.file_id
        else:
            raise ValueError("Telegram API did not return the expected audio object.")
    finally:
        if hasattr(audio_file, "close"):
            audio_file.close()


# --- Main Handlers ---


def process_chord_link_handler(
    bot: telebot.TeleBot,
    message: types.Message,
    use_case: ProcessSongUseCase,
) -> None:
    """
    Main orchestration handler: parses incoming URLs, validates commands,
    executes domain logic, and coordinates outbound publishing.
    """
    if not message.text:
        logger.warning("Received a message without text content.")
        return

    payload = _parse_song_request(message.text.strip())
    if not payload:
        logger.warning("No valid URL found in the message payload.")
        return

    target_channel = payload.target_channel
    if not target_channel:
        if payload.is_vs_only:
            target_channel = "vs"
        else:
            bot.reply_to(message, MISSING_CHANNEL_ERROR, parse_mode="Markdown")
            return

    target_thread_id = config.get_topic_thread_id(target_channel)
    if not target_thread_id:
        bot.reply_to(
            message,
            f"❌ Error: The channel `{target_channel}` does not exist or is not mapped.",
        )
        return

    status_text = (
        "🎧 Enqueuing backing track (VS) generation only..."
        if payload.is_vs_only
        else f"⏳ Processing chords and audio for channel `{target_channel}`..."
    )
    status_msg = bot.reply_to(
        message, status_text, message_thread_id=message.message_thread_id
    )

    try:
        song = use_case.execute(
            url=payload.playwright_url,
            target_channel=target_channel,
            requested_key=payload.requested_key,
            is_vs_only=payload.is_vs_only,
        )

        if not payload.is_vs_only:
            sent_pdf_msg = _send_pdf(
                bot,
                target_thread_id,
                song,
                payload.display_url,
                bool(payload.requested_key),
            )
            if sent_pdf_msg:
                song.message_id = sent_pdf_msg.message_id
                use_case.repository.save(song)

        _send_audio(bot, target_thread_id, song, payload.is_vs_only)

        if payload.is_vs_only or "--vs" in message.text:
            logger.info(
                f"Routing VS generation task for '{song.title}' to the message broker."
            )
            use_case.queue.enqueue_vs_generation(song)

        success_text = (
            "🎧 *Backing Track Request Registered!*\nThe original audio has been sent to the processing queue."
            if payload.is_vs_only
            else f"✅ Success! All materials for **{song.title}** have been posted to the `#{target_channel}` topic."
        )
        bot.reply_to(
            message,
            success_text,
            parse_mode="Markdown",
            message_thread_id=message.message_thread_id,
        )

    except Exception as e:
        logger.error(
            f"Unexpected error in chord processing handler: {e}", exc_info=True
        )
        bot.reply_to(
            message,
            f"❌ Processing error: {e}",
            message_thread_id=message.message_thread_id,
        )

    finally:
        if status_msg:
            try:
                bot.delete_message(message.chat.id, status_msg.message_id)
            except Exception as e:
                logger.debug(f"Failed to delete status message: {e}")


def generate_setlist_handler(
    bot: telebot.TeleBot,
    message: types.Message,
    use_case: ProcessSetlistUseCase,
) -> None:
    """
    Handles natural language requests to compile a setlist.
    Queries the domain layer and posts formatted deep links to the dedicated topic.
    """
    if not message.text:
        logger.warning("Received a message without text content.")
        return

    text_lower = message.text.strip().lower()
    if text_lower in ["/setlist help", "/setlist"]:
        bot.reply_to(
            message,
            SETLIST_HELP_MESSAGE,
            parse_mode="Markdown",
            message_thread_id=message.message_thread_id,
        )
        return

    try:
        setlist_result = use_case.execute(message.text.strip())
        final_text, has_content = _build_setlist_message_content(setlist_result)

        if not has_content:
            bot.reply_to(
                message,
                "⚠️ No valid songs were added to the list.",
                message_thread_id=message.message_thread_id,
            )
            return

        setlist_thread_id = config.get_topic_thread_id("setlists")
        bot.send_message(
            chat_id=config.CHAT_ID,
            text=final_text,
            parse_mode="Markdown",
            message_thread_id=setlist_thread_id,
            disable_web_page_preview=True,
        )

        bot.reply_to(
            message,
            "✅ Setlist generated and successfully published to the corresponding topic!",
            message_thread_id=message.message_thread_id,
        )

    except SongNotFoundError as err:
        error_msg = (
            f'❌ Could not find the song **"{err.song_name}"** in the archives.\n\n'
            f"Please add it via the chord link command first, then try again."
        )
        bot.reply_to(
            message,
            error_msg,
            parse_mode="Markdown",
            message_thread_id=message.message_thread_id,
        )

    except Exception as e:
        logger.error(f"Unexpected error in setlist generation flow: {e}", exc_info=True)
        bot.reply_to(
            message,
            "❌ An internal error occurred while processing the setlist.",
            message_thread_id=message.message_thread_id,
        )
