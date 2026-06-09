import logging
import re
import shutil
from pathlib import Path

import py7zr

logger = logging.getLogger(__name__)

# --- Configuration Constants ---
# 49MB buffer ensures the final payload stays safely below Telegram's 50MB strict hard limit for standard bots.
_VOLUME_SIZE_LIMIT_BYTES = 49 * 1024 * 1024
_LOCAL_BACKUP_DIR = Path("My_Saved_VSs")


def sanitize_name(music_info: str) -> tuple[str, str]:
    """
    Sanitizes raw strings to ensure cross-platform file system compatibility.

    Returns:
        tuple[str, str]: A tuple containing the safe display name and the safe underscored filename.
    """
    # Strip invalid characters that crash Windows/Linux file systems: \ / * ? : " < > |
    safe_display_name = re.sub(r'[\\/*?:"<>|]', "", music_info).strip()
    safe_fs_name = safe_display_name.replace(" ", "_")

    return safe_display_name, safe_fs_name


def organize_stems_structure(stems_folder: str) -> str:
    """Groups the raw extracted .wav audio files into a dedicated 'stems' subfolder."""
    logger.info(
        "Reorganizing file structure: moving WAV stems into a dedicated subfolder..."
    )

    base_path = Path(stems_folder)
    stems_subfolder = base_path / "stems"
    stems_subfolder.mkdir(parents=True, exist_ok=True)

    # Iterate and move only WAV files, ignoring any Demucs JSON or log artifacts
    for wav_file in base_path.glob("*.wav"):
        shutil.move(str(wav_file), str(stems_subfolder / wav_file.name))

    return str(stems_subfolder)


def save_local_backup(stems_folder: str, output_base_dir: str, safe_name: str) -> str:
    """
    Renames the processing folder to a user-friendly name and mirrors it to the local debug directory.
    """
    original_path = Path(stems_folder)
    target_beautiful_path = Path(output_base_dir) / safe_name

    # Renaming the directory ensures that when the user unzips the file, the folder has a clean name
    original_path.rename(target_beautiful_path)

    logger.info("Persisting a debug/backup copy to the local host machine...")
    backup_path = _LOCAL_BACKUP_DIR / safe_name

    # Ensure idempotency by wiping any previous interrupted backup attempts
    if backup_path.exists():
        shutil.rmtree(backup_path)

    shutil.copytree(target_beautiful_path, backup_path)
    logger.info(f"Local backup successfully saved at: {backup_path}")

    return str(target_beautiful_path)


def compress_and_chunk_7z(target_folder: str, zip_base_path: str) -> list[str]:
    """
    Compresses a directory into a 7z archive. If the resulting file exceeds the Telegram limit,
    it performs binary slicing to split the archive into compliant sequential chunks.
    """
    logger.info("Compressing and chunking archive (7z format)...")

    final_zip_path = Path(f"{zip_base_path}.7z")
    temp_zip_path = Path(f"{zip_base_path}_temp.7z")
    generated_archives = []

    try:
        # 1. Create a monolithic 7z archive first
        with py7zr.SevenZipFile(str(temp_zip_path), "w") as archive:
            archive.writeall(target_folder, arcname=Path(target_folder).name)

        total_size = temp_zip_path.stat().st_size
        logger.info(
            f"Compression complete. Total payload size: {total_size / (1024 * 1024):.2f} MB"
        )

        # 2. Check against Telegram's payload limit and slice if necessary
        if total_size <= _VOLUME_SIZE_LIMIT_BYTES:
            temp_zip_path.rename(final_zip_path)
            generated_archives.append(str(final_zip_path))
            logger.info(
                "Monolithic archive fits within payload limits. No slicing required."
            )

        else:
            logger.info(
                "Archive exceeds 49MB limit. Initiating binary slicing sequence..."
            )
            chunk_counter = 1

            with temp_zip_path.open("rb") as f_source:
                while True:
                    chunk = f_source.read(_VOLUME_SIZE_LIMIT_BYTES)
                    if not chunk:
                        break

                    chunk_name = f"{final_zip_path}.{chunk_counter:03d}"
                    with open(chunk_name, "wb") as f_chunk:
                        f_chunk.write(chunk)

                    generated_archives.append(chunk_name)
                    chunk_counter += 1

            # Wipe the monolithic file immediately to free up disk space
            temp_zip_path.unlink()

        # 3. Mirror the generated chunks to the local backup directory
        _LOCAL_BACKUP_DIR.mkdir(parents=True, exist_ok=True)
        for chunk_file in generated_archives:
            shutil.copy2(chunk_file, _LOCAL_BACKUP_DIR / Path(chunk_file).name)

        return generated_archives

    except Exception as e:
        # Failsafe cleanup to prevent massive temp files from dangling indefinitely on error
        temp_zip_path.unlink(missing_ok=True)
        logger.error(f"Compression pipeline failed: {e}", exc_info=True)
        raise RuntimeError(f"Failed to compress and chunk files: {e}") from e


def cleanup_temporary_files(
    temp_audio_path: str, output_base_dir: str, zip_base_path: str
) -> None:
    """
    Sweeps ephemeral files and directories generated during the execution cycle to prevent disk exhaustion.
    """
    logger.info("Initiating ephemeral resource cleanup...")

    Path(temp_audio_path).unlink(missing_ok=True)

    output_dir = Path(output_base_dir)
    if output_dir.exists():
        shutil.rmtree(output_dir)

    # Safely clear any leftover 7z monolithic or chunked files in the current working directory
    for zip_file in Path().glob(f"{zip_base_path}.7z*"):
        try:
            zip_file.unlink(missing_ok=True)
        except Exception as e:
            logger.warning(f"Failed to clean up temporary archive {zip_file.name}: {e}")
