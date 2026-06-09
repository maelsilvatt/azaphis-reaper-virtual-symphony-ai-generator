import logging
import tempfile
from pathlib import Path
from typing import Any

import yt_dlp

from src.ports.audio import AudioDownloaderPort

logger = logging.getLogger(__name__)


class HttpAudioDownloaderAdapter(AudioDownloaderPort):
    """
    Concrete implementation of the AudioDownloaderPort utilizing the yt-dlp engine.

    Capable of intercepting streams from video platforms or direct static files (e.g., MP4),
    executing extraction via FFmpeg, and returning the raw byte stream to the domain layer.
    """

    def _build_ydl_options(self, base_path: str) -> dict[str, Any]:
        """
        Constructs the configuration dictionary for yt-dlp.
        We enforce extraction to M4A (AAC) at 192kbps to guarantee a consistent,
        high-quality audio baseline across unpredictable media sources, ensuring
        compatibility with downstream processing tools.
        """
        return {
            "format": "bestaudio/best",
            "outtmpl": f"{base_path}.%(ext)s",
            "quiet": True,
            "no_warnings": True,
            "nocheckcertificate": True,
            "postprocessors": [
                {
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": "m4a",
                    "preferredquality": "192",
                }
            ],
        }

    def download_by_url(self, url: str) -> bytes:
        logger.info(f"Downloading reference audio track from target URL: {url}")

        # A TemporaryDirectory is used to strictly isolate concurrent download processes.
        # It guarantees the OS will automatically purge the intermediate disk artifacts
        # (the raw video and processed M4A) once the context block exits, preventing disk leaks.
        with tempfile.TemporaryDirectory() as temp_dir:
            base_path = Path(temp_dir) / "reference_audio"
            expected_output_file = base_path.with_suffix(".m4a")

            ydl_opts = self._build_ydl_options(str(base_path))

            try:
                # yt-dlp downloads the optimal media file locally, and its post-processor
                # invokes FFmpeg to extract and normalize the raw audio into an M4A container.
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    ydl.download([url])

                if not expected_output_file.exists():
                    raise FileNotFoundError(
                        f"Post-processed M4A file not found at expected path: {expected_output_file}"
                    )

                # Hexagonal transition: Pull the physical file from disk into sterile memory
                # so the domain layer never interacts directly with the file system.
                audio_bytes = expected_output_file.read_bytes()

                logger.info(
                    f"Audio track successfully extracted and read into memory. Size: {len(audio_bytes)} bytes"
                )

                return audio_bytes

            except Exception as e:
                logger.error(
                    f"Failed to extract audio track from source {url}.", exc_info=True
                )
                raise RuntimeError(f"Audio downloader adapter failure: {e}") from e
