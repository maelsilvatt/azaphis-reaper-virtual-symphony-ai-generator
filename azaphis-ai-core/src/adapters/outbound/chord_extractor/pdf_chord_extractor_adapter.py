import io
import logging
import re
from typing import List

import pdfplumber

import config
from src.ports.chord_extractor import ChordExtractorPort

logger = logging.getLogger(__name__)

# --- Pre-compiled Regular Expressions ---
# Combined regex for pagination, strumming patterns, and visual dividers to reduce runtime overhead
_NOISE_LINE_REGEX = re.compile(
    r"^\s*\d+\s*$|"  # Standalone page numbers
    r"^\s*page\s*\d+\s*$|"  # "Page X"
    r"^\s*\d+\s*/\s*\d+\s*$|"  # Page fractions (e.g., 1 / 3)
    r"^[\s↑↓→←\s]+$|"  # Strumming arrows
    r"^[\s\-_*=+.#]+$",  # Dividers and separator lines
    re.IGNORECASE,
)

_STRUCTURAL_TAG_REGEX = re.compile(r"^\[[^\]]+\]$")
_PUNCTUATION_CLEANER_REGEX = re.compile(r"[()\[\],.!?_><]")

# Matches standard musical chord notations, extensions, and bass inversions
_CHORD_REGEX = re.compile(
    r"^[A-G]"
    r"[#B]?"
    r"(M|7|9|11|13|SUS|DIM|AUG|ADD|MAJ|MIN|ALT|O|\+|-|#|B|\d)*"
    r"(?:\s?/[A-G][#B]?(?:M|7|\d)*)?$"
)

# Connectives commonly found in Portuguese/English lyrics that might be misidentified as chords (e.g., 'A', 'E')
_PROTECTED_CONNECTIVES = {"a", "e", "o", "do", "da", "no", "na"}

# Markers indicating song metadata lines that should be preserved entirely
_METADATA_MARKERS = {"tuning:", "afinação:", "key:", "tom:"}


class PdfChordExtractorAdapter(ChordExtractorPort):
    """
    Concrete implementation of the ChordExtractorPort using pdfplumber.

    Filters raw PDF text to isolate lyrics from musical notation. It achieves this
    by identifying and dropping lines that contain only chords, tablature, or pagination,
    yielding a clean lyrical text that preserves structural flow.
    """

    def _is_useless_line(self, line: str) -> bool:
        """Identifies structural noise, tablatures, or metadata we explicitly want to ignore."""
        if _NOISE_LINE_REGEX.match(line):
            return True

        line_lower = line.lower().strip()
        if any(keyword in line_lower for keyword in config.IGNORE_CHORD_KEYWORDS):
            return True

        # Heuristic for guitar tablatures (lines heavily featuring pipes and dashes)
        if "|" in line and ("-" in line or "–" in line):
            return True

        return False

    def _is_chord(self, token: str) -> bool:
        """Checks if a normalized text token structurally matches musical chord syntax."""
        token_clean = token.strip(" #/()[]{}><").upper()
        return bool(token_clean and _CHORD_REGEX.match(token_clean))

    def _strip_chords_preserve_text(self, line: str) -> str:
        """
        Scans a line to determine its primary purpose (lyrics vs. chords).
        If deemed lyrical, it surgically removes interlaced chords. If it contains
        only chords and connectives, it drops the line entirely.
        """
        line_stripped = line.strip()
        if not line_stripped:
            return ""

        line_lower = line_stripped.lower()

        # Preserve explicit metadata keys and section tags (e.g., [Chorus])
        if any(marker in line_lower for marker in _METADATA_MARKERS):
            return line_stripped

        if _STRUCTURAL_TAG_REGEX.match(line_stripped):
            return line_stripped

        tokens = line_stripped.split()

        # Core Heuristic: A legitimate lyric line must contain "real words".
        # If every token in the line is either a valid musical chord or an isolated
        # connective (like 'A' or 'E'), the line is merely a chord progression sequence masquerading as text.
        contains_lyrical_content = any(
            not self._is_chord(_PUNCTUATION_CLEANER_REGEX.sub("", t).strip())
            and t.lower() not in _PROTECTED_CONNECTIVES
            for t in tokens
            if "[" not in t and "]" not in t
        )

        if not contains_lyrical_content:
            return ""

        # Since we've verified this is a lyrics line, we filter out the chords
        # while safely preserving words and protected connectives.
        clean_tokens: List[str] = []
        for token in tokens:
            if "[" in token or "]" in token:
                clean_tokens.append(token)
                continue

            token_clean = _PUNCTUATION_CLEANER_REGEX.sub("", token).strip()

            if token_clean.lower() in _PROTECTED_CONNECTIVES or not self._is_chord(
                token_clean
            ):
                clean_tokens.append(token)

        return " ".join(clean_tokens).strip()

    def extract_from_pdf(self, pdf_bytes: bytes) -> str:
        logger.info("Initiating PDF text extraction and sanitization...")
        if not pdf_bytes:
            return ""

        try:
            page_texts: List[str] = []

            # We use an in-memory byte stream to avoid expensive disk I/O operations
            with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
                for page in pdf.pages:
                    extracted_text = page.extract_text()
                    if extracted_text:
                        page_texts.append(extracted_text)

            raw_text = "\n".join(page_texts)
            clean_lines: List[str] = []

            for line in raw_text.splitlines():
                if self._is_useless_line(line):
                    continue

                chordless_line = self._strip_chords_preserve_text(line)
                if not chordless_line:
                    continue

                # Deduplicate consecutive identical lines (common artifact from headers/page breaks)
                if clean_lines and chordless_line == clean_lines[-1]:
                    continue

                clean_lines.append(chordless_line)

            return "\n".join(clean_lines)

        except Exception as e:
            logger.error(
                f"Critical error within the PDF extraction adapter: {e}", exc_info=True
            )
            raise RuntimeError(f"Failed to process and clean PDF document: {e}") from e
