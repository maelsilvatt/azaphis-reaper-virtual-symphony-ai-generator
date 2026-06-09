import logging
import re
import uuid
from pathlib import Path

import librosa

logger = logging.getLogger(__name__)

# --- Reaper Project Constants ---
_COLOR_YELLOW = "16842751"
_COLOR_RED = "16777471"

_PAN_CENTER = "0"
_PAN_LEFT = "-1"  # Used for guide/click tracks
_PAN_RIGHT = "1"  # Used for instrument tracks

_FOLDER_OPEN = 1
_FOLDER_NORMAL = 0
_FOLDER_CLOSE = -1


def _build_track_block(
    track_name: str,
    stems_folder_name: str,
    audio_file: Path | None = None,
    pan: str = _PAN_CENTER,
    color: str = _COLOR_YELLOW,
    folder_state: int = _FOLDER_NORMAL,
    item_index: int = 0,
) -> str:
    """
    Constructs the internal XML-like structure for a specific Reaper track.
    If an audio_file is provided, it dynamically calculates its duration and binds an ITEM block.
    """
    track_guid = f"{{{uuid.uuid4()}}}".upper()

    # Base TRACK block
    block = f"""  <TRACK {track_guid}
    NAME "{track_name}"
    PEAKCOL {color}
    BEAT -1
    VOLPAN 1 {pan} -1 -1 1
    MUTESOLO 0 0 0
    IPHASE 0
    PLAYOFFS 0 1
    ISBUS {folder_state} 0
    BUSCOMP 0 0 0 0 0
    SHOWINMIX 1 0.6667 0.5 1 0.5 0 0 0 0
    VU 2
    TRACKHEIGHT 0 0 0 0 0 0 0
    INQ 0 0 0 0.5 100 0 0 100
    NCHAN 2
    FX 1
    TRACKID {track_guid}
    PERF 0
    MIDIOUT -1
    MAINSEND 1 0\n"""

    # Audio ITEM block
    if audio_file:
        relative_reaper_path = f"{stems_folder_name}/{audio_file.name}"

        try:
            # Dynamically read the exact track duration to ensure perfect looped boundaries in Reaper
            duration = librosa.get_duration(path=str(audio_file))
        except Exception as e:
            logger.error(
                f"Failed to read duration for {audio_file.name}: {e}", exc_info=True
            )
            duration = (
                300.0  # Fallback to 5 minutes to prevent Reaper project corruption
            )

        item_guid = f"{{{uuid.uuid4()}}}".upper()
        source_guid = f"{{{uuid.uuid4()}}}".upper()

        block += f"""    <ITEM
      POSITION 0
      SNAPOFFS 0
      LENGTH {duration}
      LOOP 1
      ALLTAKES 0
      FADEIN 1 0 0 1 0 0 0
      FADEOUT 1 0 0 1 0 0 0
      MUTE 0 0
      SEL 0
      IGUID {item_guid}
      IID {item_index + 1}
      NAME "{audio_file.name}"
      VOLPAN 1 0 1 -1
      SOFFS 0
      PLAYRATE 1 1 0 -1 0 0.0025
      CHANMODE 0
      GUID {source_guid}
      <SOURCE WAVE        
        FILE "{relative_reaper_path}"
      >
    >
"""
    # Close the TRACK block
    block += "  >\n"
    return block


def generate_reaper_project(
    root_folder: str | Path, stems_folder: str | Path, song_name: str
) -> bool:
    """
    Generates a .RPP Reaper project file, automatically organizing stems into two routed folder buses:
    - 🎧 MASTER GUIDE (Yellow) containing Click and Vocal Cues panned Left.
    - 🎸 MASTER VS (Red) containing all instrument stems panned Right.
    """
    logger.info(f"Initiating Reaper project generation for: {song_name}")

    root_path = Path(root_folder)
    stems_path = Path(stems_folder)

    audio_files = list(stems_path.glob("*.wav"))

    if not audio_files:
        logger.error(f"No WAV audio stems found in target directory: {stems_path}")
        return False

    # 1. Dynamically Extract the Master BPM
    bpm = 120.0
    for file_path in audio_files:
        file_name_lower = file_path.name.lower()
        if "click" in file_name_lower:
            match = re.search(r"(\d+)[\s_-]*bpm", file_name_lower)
            if match:
                bpm = float(match.group(1))
                logger.info(
                    f"Master BPM {bpm} successfully parsed from: {file_path.name}"
                )
                break

    # 2. Categorize Tracks (Guides vs Instruments)
    guide_files: list[Path] = []
    instrument_files: list[Path] = []

    for file_path in audio_files:
        file_name_lower = file_path.name.lower()
        if "click" in file_name_lower or "guia" in file_name_lower:
            guide_files.append(file_path)
        else:
            instrument_files.append(file_path)

    # 3. Initialize the Project Header
    rpp_content = f"""<REAPER_PROJECT 0.1 "Gerador_VS_Worker" 1778959415 0
  TEMPO {bpm} 4 4 0
  SAMPLERATE 44100 0 0
"""

    stems_folder_name = stems_path.name

    # --- 4. Render Guide Bus (Folder 1) ---
    if guide_files:
        # Create the Bus Master Track (Opening the folder)
        rpp_content += _build_track_block(
            track_name="🎧 MASTER GUIA",
            stems_folder_name=stems_folder_name,
            pan=_PAN_CENTER,
            color=_COLOR_YELLOW,
            folder_state=_FOLDER_OPEN,
        )

        for i, file_path in enumerate(guide_files):
            # The last track in the group must signal Reaper to close the folder
            f_state = _FOLDER_CLOSE if i == len(guide_files) - 1 else _FOLDER_NORMAL
            display_name = file_path.stem.upper()

            rpp_content += _build_track_block(
                track_name=display_name,
                stems_folder_name=stems_folder_name,
                audio_file=file_path,
                pan=_PAN_LEFT,
                color=_COLOR_YELLOW,
                folder_state=f_state,
                item_index=i,
            )

    # --- 5. Render Instrument Bus (Folder 2) ---
    if instrument_files:
        # Create the Bus Master Track (Opening the folder)
        rpp_content += _build_track_block(
            track_name="🎸 MASTER VS",
            stems_folder_name=stems_folder_name,
            pan=_PAN_CENTER,
            color=_COLOR_RED,
            folder_state=_FOLDER_OPEN,
        )

        for i, file_path in enumerate(instrument_files):
            # The last track in the group must signal Reaper to close the folder
            f_state = (
                _FOLDER_CLOSE if i == len(instrument_files) - 1 else _FOLDER_NORMAL
            )
            display_name = file_path.stem.upper()

            rpp_content += _build_track_block(
                track_name=display_name,
                stems_folder_name=stems_folder_name,
                audio_file=file_path,
                pan=_PAN_RIGHT,
                color=_COLOR_RED,
                folder_state=f_state,
                item_index=i + 10,
            )

    # 6. Finalize and Export the Project
    rpp_content += ">\n"

    rpp_path = root_path / f"{song_name}.RPP"

    with rpp_path.open("w", encoding="utf-8") as f:
        f.write(rpp_content)

    logger.info(f"Reaper project (.RPP) successfully generated at: {rpp_path}")
    return True
