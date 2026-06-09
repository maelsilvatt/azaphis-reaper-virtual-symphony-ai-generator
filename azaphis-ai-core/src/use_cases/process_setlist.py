import datetime
import logging
import re
from typing import Any, Dict, Optional

from src.domain.models import Song
from src.ports.database import MusicRepositoryPort

logger = logging.getLogger(__name__)

# --- Pre-compiled Regular Expressions for Performance ---
WEEKDAY_REGEX = re.compile(
    r"\b(sunday|monday|tuesday|wednesday|thursday|friday|saturday)\b", re.IGNORECASE
)

CATEGORY_TRIGGERS = {
    "pop": re.compile(r"\b(pop|group\s+a)\b", re.IGNORECASE),
    "rock": re.compile(r"\b(rock|group\s+b)\b", re.IGNORECASE),
    "acoustic": re.compile(r"\b(acoustic|group\s+c)\b", re.IGNORECASE),
}


class SongNotFoundError(Exception):
    """Domain exception raised when the repository fails to resolve a requested song."""

    def __init__(self, song_name: str):
        self.song_name = song_name
        super().__init__(f"Song not found: {song_name}")


class ProcessSetlistUseCase:
    def __init__(self, repository: MusicRepositoryPort):
        self.repository = repository

    def _calculate_next_date(self, text_day: str) -> str:
        """Calculates the date for the upcoming occurrence of a specific weekday."""
        today = datetime.date.today()
        weekday_map = {
            "monday": 0,
            "tuesday": 1,
            "wednesday": 2,
            "thursday": 3,
            "friday": 4,
            "saturday": 5,
            "sunday": 6,
        }

        match = WEEKDAY_REGEX.search(text_day)
        target_weekday = (
            weekday_map.get(match.group(1).lower(), today.weekday())
            if match
            else today.weekday()
        )

        # Using modulo 7 ensures the calculation correctly wraps around to the next week
        days_ahead = (target_weekday - today.weekday()) % 7
        next_date = today + datetime.timedelta(days=days_ahead)

        return next_date.strftime("%d/%m/%Y")

    def _get_initial_structure(self) -> Dict[str, Any]:
        """Builds the baseline setlist dictionary structure with generic metadata fields."""
        return {
            "metadata": {
                "service_day": "EVENT",
                "date": datetime.date.today().strftime("%d/%m/%Y"),
            },
            "categories": {
                "pop": {"title": "🎤 1. Pop / Group A", "songs": []},
                "rock": {"title": "🎸 2. Rock / Group B", "songs": []},
                "acoustic": {"title": "🎵 3. Acoustic / Group C", "songs": []},
            },
        }

    def _detect_category(self, line: str) -> Optional[str]:
        """Scans the current text line against regex triggers to identify context shifts."""
        for category, regex in CATEGORY_TRIGGERS.items():
            if regex.search(line):
                return category
        return None

    def _process_song_line(
        self, line: str, category: str, setlist_data: Dict[str, Any]
    ) -> None:
        """Extracts and resolves song entities from a comma-separated line."""
        raw_songs = [song.strip() for song in line.split(",") if song.strip()]

        for song_name in raw_songs:
            # Delegate the fuzzy search matching to the external repository port
            results = self.repository.fuzzy_search(song_name)

            if not results:
                raise SongNotFoundError(song_name)

            # Optimistically map the highest-confidence result
            closest_match: Song = results[0]
            setlist_data["categories"][category]["songs"].append(closest_match)

    def execute(self, text_block: str) -> Dict[str, Any]:
        """
        Parses raw unstructured setlist text into a categorized dictionary
        containing validated domain 'Song' entities and normalized metadata.
        """
        logger.info("Starting setlist parsing and structural processing...")

        lines = [line.strip() for line in text_block.splitlines() if line.strip()]
        if not lines:
            return self._get_initial_structure()

        # Sanitize the command invocation string from the payload if it exists
        lines[0] = lines[0].replace("/setlist", "").strip()
        lines = [line for line in lines if line]

        setlist_data = self._get_initial_structure()
        current_category = "pop"  # Default fallback context

        for line in lines:
            line_lower = line.lower()

            # Skip lines formatted as parenthetical notes (often used for BPM or keys)
            if line_lower.startswith("(") or line_lower.endswith(")"):
                continue

            # Override default metadata if an explicit date or day is declared
            if WEEKDAY_REGEX.search(line_lower):
                clean_day = (
                    line_lower.replace("event on", "")
                    .replace("event", "")
                    .strip()
                    .upper()
                )
                setlist_data["metadata"]["service_day"] = (
                    f"EVENT ON {clean_day}" if clean_day else "EVENT"
                )
                setlist_data["metadata"]["date"] = self._calculate_next_date(line_lower)
                continue

            # Shift the active processing category if a trigger word is found
            detected_category = self._detect_category(line_lower)
            if detected_category:
                current_category = detected_category
                continue

            # Assuming the line is not metadata or a shift trigger, process it as song data
            self._process_song_line(line, current_category, setlist_data)

        return setlist_data
