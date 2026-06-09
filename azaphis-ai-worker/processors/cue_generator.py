import asyncio
import gc
import logging
import os
import re
from dataclasses import dataclass

import edge_tts
import numpy as np
import soundfile as sf
import torch
from faster_whisper import WhisperModel

logger = logging.getLogger(__name__)


@dataclass
class SectionCue:
    """Internal domain contract representing a song's structural block."""

    section_type: str
    original_label: str
    anchor_phrase: str | None = None


# Default duration of instrumental sections in musical bars (compassos)
DEFAULT_BARS = {
    "INTRO": 4,
    "SOLO": 4,
    "BRIDGE": 4,
    "PONTE": 4,
    "OUTRO": 4,
    "FINAL": 4,
}


async def _generate_batch_tts_audio(path_to_text_map: dict[str, str]) -> None:
    """Generates multiple TTS audio files concurrently in a single async session."""
    tasks = []
    for path, text in path_to_text_map.items():
        if not os.path.exists(path):
            # The voice model remains in pt-BR as it dictates the spoken output language
            communicate = edge_tts.Communicate(text, "pt-BR-FranciscaNeural")
            tasks.append(communicate.save(path))

    if tasks:
        logger.info(f"Generating {len(tasks)} vocal cues via Microsoft TTS...")
        await asyncio.gather(*tasks)


def generate_consolidated_guide_track(
    stems_folder: str, llm_chord_data: dict, bpm: float
) -> bool:
    """
    Consumes LLM structured data, calculates section timestamps using Faster-Whisper,
    and generates a perfectly grid-aligned metronome/vocal count-in track.
    """
    vocals_path = os.path.join(stems_folder, "vocals.wav")
    guide_output_path = os.path.join(stems_folder, "guia_completa.wav")
    samples_folder = "audios_guia"

    os.makedirs(samples_folder, exist_ok=True)

    if not llm_chord_data or not os.path.exists(vocals_path):
        logger.warning(
            "Insufficient data or missing vocal stem. Aborting guide generation."
        )
        return False

    # 1. Map LLM JSON output to Domain Dataclasses
    cues: list[SectionCue] = []
    song_items = llm_chord_data.get("musica_estruturada", [])

    for item in song_items:
        section_type = item.get("secao", "VERSO").upper()
        lyrics = item.get("letra_limpa", "").strip()

        # Extract the first line to serve as an anchor for the Whisper transcription match
        first_line = lyrics.split("\n")[0].strip() if lyrics else None

        cues.append(
            SectionCue(
                section_type=section_type,
                original_label=section_type,
                anchor_phrase=first_line or None,
            )
        )

    # 2. Batch prepare and generate required TTS samples
    tts_mapping = {
        os.path.join(samples_folder, "dois.wav"): "dois",
        os.path.join(samples_folder, "tres.wav"): "três",
        os.path.join(samples_folder, "quatro.wav"): "quatro",
    }

    for cue in cues:
        clean_name = f"{re.sub(r'[^a-zA-Z0-9]', '_', cue.original_label.lower())}.wav"
        section_path = os.path.join(samples_folder, clean_name)
        tts_mapping[section_path] = cue.original_label.title()

    asyncio.run(_generate_batch_tts_audio(tts_mapping))

    # 3. Load Whisper and Extract Vocal Timestamps
    logger.info("Loading Faster-Whisper for vocal alignment...")
    gc.collect()
    torch.cuda.empty_cache()

    try:
        model = WhisperModel("small", device="cuda", compute_type="int8_float16")
        segments_generator, _ = model.transcribe(
            vocals_path, language="pt", beam_size=5
        )
        segments = list(segments_generator)
    finally:
        # Guarantee VRAM cleanup immediately after transcription completes
        del model
        gc.collect()
        torch.cuda.empty_cache()

    # Read audio using Soundfile (significantly faster raw I/O than Librosa)
    vocal_audio, sample_rate = sf.read(vocals_path, dtype="float32")

    # Force mono conversion if the vocal stem is stereo
    if len(vocal_audio.shape) > 1:
        vocal_audio = np.mean(vocal_audio, axis=1)

    master_guide_audio = np.zeros_like(vocal_audio)

    # 4. Musical Grid Math
    beat_duration = 60.0 / bpm
    bar_duration = beat_duration * 4

    def _get_section_duration(sec_type: str) -> float:
        bars = DEFAULT_BARS.get(sec_type.upper(), 4)
        return bars * bar_duration

    start_times = [None] * len(cues)
    end_times = [None] * len(cues)

    # Pass A: Forward linear match for sung segments
    segment_idx = 0
    for i, cue in enumerate(cues):
        if not cue.anchor_phrase:
            continue

        clean_phrase = cue.anchor_phrase.lower().strip()
        for j in range(segment_idx, len(segments)):
            seg_text = segments[j].text.lower().strip()
            if clean_phrase in seg_text:
                start_times[i] = segments[j].start
                end_times[i] = segments[j].end
                segment_idx = j + 1
                break

    # Pass B: Reverse sweep (Right to Left) for missing instrumental starts
    for i in range(len(cues) - 2, -1, -1):
        if start_times[i] is None and start_times[i + 1] is not None:
            inst_duration = _get_section_duration(cues[i].section_type)
            start_times[i] = max(0.0, start_times[i + 1] - inst_duration)

    # Pass C: Forward sweep (Left to Right) for remaining unmapped sections
    for i in range(1, len(cues)):
        if start_times[i] is None and start_times[i - 1] is not None:
            if end_times[i - 1] is not None:
                # Fine-tune: round the end of the sung phrase to the next full musical bar
                sung_end_time = end_times[i - 1]
                elapsed_bars = np.ceil(sung_end_time / bar_duration)
                start_times[i] = elapsed_bars * bar_duration
            else:
                prev_duration = (
                    bar_duration * 4
                    if cues[i - 1].anchor_phrase
                    else _get_section_duration(cues[i - 1].section_type)
                )
                start_times[i] = start_times[i - 1] + prev_duration

    # 5. Timeline Injection of TTS Samples
    for i, cue in enumerate(cues):
        target_start_time = start_times[i]
        if target_start_time is None:
            logger.warning(
                f"Failed to estimate timing for section: {cue.original_label}"
            )
            continue

        # Calculate the preparatory count-in window (exactly 1 bar prior to section start)
        t1_beat = max(0.0, target_start_time - bar_duration)
        t2_beat = t1_beat + (beat_duration * 1)
        t3_beat = t1_beat + (beat_duration * 2)
        t4_beat = t1_beat + (beat_duration * 3)

        count_in_script = [
            {"text": cue.original_label, "timestamp": t1_beat},
            {"text": "dois", "timestamp": t2_beat},
            {"text": "tres", "timestamp": t3_beat},
            {"text": "quatro", "timestamp": t4_beat},
        ]

        for step in count_in_script:
            if step["text"] in ["dois", "tres", "quatro"]:
                sample_path = os.path.join(samples_folder, f"{step['text']}.wav")
            else:
                clean_name = f"{re.sub(r'[^a-zA-Z0-9]', '_', step['text'].lower())}.wav"
                sample_path = os.path.join(samples_folder, clean_name)

            if os.path.exists(sample_path):
                sample_audio, _ = sf.read(sample_path, dtype="float32")
                if len(sample_audio.shape) > 1:
                    sample_audio = np.mean(sample_audio, axis=1)

                start_idx = int(step["timestamp"] * sample_rate)
                end_idx = min(start_idx + len(sample_audio), len(master_guide_audio))

                # Truncate sample if it overflows the master track length
                actual_length = end_idx - start_idx
                if actual_length > 0:
                    master_guide_audio[start_idx:end_idx] += sample_audio[
                        :actual_length
                    ]

        logger.info(
            f"Guide Scheduled: [{cue.original_label} -> 2 -> 3 -> 4] at {target_start_time:.2f}s"
        )

    # 6. Export Final Audio
    sf.write(guide_output_path, master_guide_audio, sample_rate)
    logger.info("Master guide track successfully assembled and exported.")

    return True
