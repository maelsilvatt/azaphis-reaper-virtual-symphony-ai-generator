import logging
import subprocess
from pathlib import Path

logger = logging.getLogger(__name__)


def separate_audio_stems(input_path: str, output_folder: str) -> str | None:
    """
    Executes the Demucs AI model via subprocess to separate an audio file into 6 isolated stems.

    Args:
        input_path (str): The absolute or relative path to the source audio file.
        output_folder (str): The root directory where Demucs will write the extracted stems.

    Returns:
        str | None: The absolute path to the specific subfolder containing the separated stems,
                    or None if the GPU process fails.
    """
    logger.info(f"Initiating Demucs GPU audio separation for: {input_path}")

    # Command construction:
    # -n htdemucs_6s: Explicitly requests the 6-stem model (vocals, bass, drums, other, piano, guitar).
    # -d cuda: Forcibly routes the tensor operations to the Nvidia GPU to prevent massive CPU bottlenecking.
    command = [
        "demucs",
        "-n",
        "htdemucs_6s",
        "-d",
        "cuda",
        "-o",
        output_folder,
        input_path,
    ]

    try:
        # Architectural Note: We intentionally omit `capture_output=True`.
        # This allows Demucs' native tqdm progress bars and underlying CUDA C++ logs to stream
        # directly to the Docker stdout. This provides real-time observability in container logs
        # without buffering and blocking the Python process memory.
        subprocess.run(command, check=True)

        logger.info("Demucs separation completed successfully. GPU VRAM released.")

        # Demucs automatically scopes its outputs inside a directory named after the chosen model,
        # and further nests the stems inside a folder named after the original audio file (minus the extension).
        base_name = Path(input_path).stem
        stems_folder = Path(output_folder) / "htdemucs_6s" / base_name

        return str(stems_folder)

    except subprocess.CalledProcessError as e:
        # Because capture_output is omitted, the exact CUDA/Demucs stack trace is already printed to stdout.
        # We catch and log the return code here strictly for application telemetry and error tracking.
        logger.error(
            f"Critical GPU/Demucs process failure. Exit code: {e.returncode}",
            exc_info=True,
        )
        return None
