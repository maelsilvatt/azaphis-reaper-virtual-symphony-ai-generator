from config import logger
import services.telegram_service as telegram_service
import services.storage_service as storage_service

# AI Models and Audio Processing
from processors.demucs_engine import separate_audio_stems
from processors.click_generator import generate_click_track
from processors.reaper_generator import generate_reaper_project
from processors.llm_chord_structurer import structure_chord_with_llm
from processors.cue_generator import generate_consolidated_guide_track


def process_vs_task(payload: dict) -> None:
    """
    Orchestrates the end-to-end Virtual Symphony (VS) generation pipeline:
    Audio Download -> AI Stem Separation -> Dynamic Click & Guide Tracks ->
    Reaper Project Generation -> Compression -> Telegram Upload.
    """
    file_id = payload.get("file_id")
    chat_id = payload.get("chat_id")
    thread_id = payload.get("message_thread_id")
    music_info = payload.get("music_info")
    chord_chart_text = payload.get("chord_chart", "")

    # File system and path configuration
    safe_name, safe_filename = storage_service.sanitize_name(music_info)
    temp_audio_path = f"temp_{file_id}.m4a"
    output_base_dir = f"output_{file_id}"
    zip_path = f"VS_{safe_filename}"

    # Establish an optimistic UI state so the user knows the background worker picked up the job
    status_msg = telegram_service.send_status_message(
        chat_id,
        thread_id,
        f"⚙️ *Worker Local acionado!*\nIniciando separação de hastes (VS) para `{music_info}` via GPU. Isso pode levar alguns minutos...",
    )

    try:
        # 1. Inbound Infrastructure (Download via Telegram API)
        telegram_service.download_telegram_audio(file_id, temp_audio_path)

        # 2. AI Core Processing: Demucs Stem Separation
        logger.info("Triggering Demucs GPU stem separation...")
        stems_folder = separate_audio_stems(temp_audio_path, output_base_dir)
        if not stems_folder:
            raise RuntimeError("Internal failure within the Demucs AI engine.")

        # 3. Audio Engineering: Dynamic Click Track Generation
        logger.info(
            "Triggering Librosa for transient analysis and click track synthesis..."
        )
        detected_bpm = generate_click_track(stems_folder)
        if not detected_bpm:
            raise RuntimeError(
                "Failed to analyze transients and calculate the master BPM."
            )

        # 4. AI Vocal Guide Track Generation
        logger.info("Initiating AI-driven vocal guide track synthesis...")

        # Structure raw chords into a strict JSON schema via LLM (Llama 3.1)
        structured_chord_json = structure_chord_with_llm(chord_chart_text)

        # Inject perfectly aligned vocal count-ins into the timeline
        generate_consolidated_guide_track(
            stems_folder, structured_chord_json, detected_bpm
        )

        # 5. File System Organization
        organized_stems_folder = storage_service.organize_stems_structure(stems_folder)

        # 6. DAW Automation: Reaper Project Generation
        logger.info(f"Generating .RPP Reaper project for: {safe_name}...")
        generate_reaper_project(
            root_folder=stems_folder,
            stems_folder=organized_stems_folder,
            song_name=safe_name,
        )

        # 7. Local Backup and Normalization
        stems_folder = storage_service.save_local_backup(
            stems_folder, output_base_dir, safe_name
        )

        # 8. Compression & Chunking (Required to bypass Telegram's 50MB bot upload limits)
        generated_archives = storage_service.compress_and_chunk_7z(
            stems_folder, zip_path
        )

        # 9. Outbound Infrastructure (Upload to Telegram)
        telegram_service.send_chunked_documents(
            chat_id, thread_id, music_info, generated_archives
        )

    except Exception as e:
        logger.error(f"Failed to process VS task: {e}", exc_info=True)
        telegram_service.send_error_message(
            chat_id, thread_id, f"❌ Erro no processamento de IA para {music_info}."
        )

    finally:
        # 10. Resource Cleanup & UX Teardown
        # Guaranteed execution to prevent disk space exhaustion and remove dangling UI loading states
        if status_msg:
            telegram_service.delete_message(
                chat_id, getattr(status_msg, "message_id", None)
            )

        storage_service.cleanup_temporary_files(
            temp_audio_path, output_base_dir, zip_path
        )
        logger.info("Execution cycle completed. Ephemeral resources safely purged.")
