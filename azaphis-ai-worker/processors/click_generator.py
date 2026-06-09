import logging
import os

import librosa
import soundfile as sf

logger = logging.getLogger(__name__)


def generate_click_track(stems_folder: str) -> float | None:
    """
    Analyzes the 'drums.wav' stem to calculate the dynamic BPM and
    synthesizes a synchronized click track using Librosa.

    Args:
        stems_folder (str): The directory containing the extracted audio stems.

    Returns:
        float | None: The calculated BPM if successful, or None if the process fails or the stem is missing.
    """
    drums_path = os.path.join(stems_folder, "drums.wav")

    if not os.path.exists(drums_path):
        logger.error(f"Drum stem not found at: {drums_path}")
        return None

    logger.info("Analyzing drum transients to calculate BPM...")

    try:
        # Forces a standard 44.1kHz sample rate to guarantee consistent transient analysis
        audio_signal, sample_rate = librosa.load(drums_path, sr=44100)

        # beat_track returns the estimated tempo and the frame indices of detected beats
        tempo_data, beat_frames = librosa.beat.beat_track(
            y=audio_signal, sr=sample_rate
        )

        # Librosa >= 0.10 returns tempo as a numpy array
        # This extraction safely handles both to prevent TypeErrors.
        bpm = (
            float(tempo_data[0])
            if hasattr(tempo_data, "__iter__")
            else float(tempo_data)
        )
        logger.info(f"Successfully detected BPM: {bpm:.1f}")

        # Synthesize an audible click track perfectly aligned with the detected beat frames
        click_audio = librosa.clicks(
            frames=beat_frames, sr=sample_rate, length=len(audio_signal)
        )

        bpm_rounded = int(round(bpm))
        click_track_path = os.path.join(stems_folder, f"click_{bpm_rounded}_bpm.wav")

        # Export using soundfile to maintain a lightweight standard WAV format
        sf.write(click_track_path, click_audio, sample_rate)

        logger.info(
            f"Synthetic click track successfully exported to: 'click_{bpm_rounded}_bpm.wav'"
        )
        return bpm

    except Exception as e:
        logger.error(
            f"Mathematical or processing error during Librosa execution: {e}",
            exc_info=True,
        )
        return None
