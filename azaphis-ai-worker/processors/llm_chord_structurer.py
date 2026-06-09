import json
import logging
import os
from typing import Any

from ollama import Client

logger = logging.getLogger(__name__)

_OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")
_client = Client(host=_OLLAMA_HOST)

_SYSTEM_PROMPT = """You are an AI assistant specialized in musical structuring and audio engineering.
Your task is to receive a pre-sanitized chord text, remove any remaining musical artifacts (such as isolated chords, single letters like 'A', 'E', 'B' that functioned as chords, residual tablature, or repetition instructions), and strictly structure the content into the provided JSON schema.

Critical Guidelines:
1. Identify structural tags in the text (e.g., [Intro], [Verse 1], [Chorus], [Bridge], [Solo], [Outro]).
2. Normalize section names by mapping them strictly to one of these standardized terms: "INTRO", "VERSE", "CHORUS", "BRIDGE", "SOLO", "OUTRO". (Example: 'Verse 1' and 'Verse 2' must become "VERSE").
3. In the "clean_lyrics" field, remove any floating chords that escaped previous filters. Keep ONLY the actual lyrics belonging to that section. If the section is instrumental (like INTRO or SOLO), the "clean_lyrics" field must be an empty string "".
4. Ignore residual vertical bars or isolated bar numbers.
5. Do not add any explanation, introduction, or text outside the JSON object. Your response must be solely and exclusively a valid JSON object.

The JSON must follow exactly this key structure:
{
  "structured_song": [
    {
      "section": "STANDARDIZED_STRING",
      "clean_lyrics": "STRING_WITH_LYRICS_OR_EMPTY"
    }
  ]
}
"""

_FALLBACK_STRUCTURE = {
    "structured_song": [
        {"section": "INTRO", "clean_lyrics": ""},
        {"section": "OUTRO", "clean_lyrics": ""},
    ]
}


def structure_chord_with_llm(chord_text: str) -> dict[str, Any]:
    """
    Sends the sanitized chord text to a local LLM to structure it into a predictable JSON schema.

    Relies on Ollama's 'format="json"' feature to enforce valid JSON outputs at the grammar level,
    bypassing the need for complex and brittle regex parsing on the LLM's response.
    """
    logger.info("Triggering Llama 3.1 for musical section structuring...")

    if not chord_text.strip():
        logger.warning(
            "Empty chord text received. Returning default fallback structure."
        )
        return _FALLBACK_STRUCTURE

    try:
        response = _client.generate(
            model="llama3.1:8b",
            prompt=chord_text,
            system=_SYSTEM_PROMPT,
            format="json",
            options={"temperature": 0.1},
        )

        # Convert the raw JSON string from the LLM into a native Python dictionary
        structured_data = json.loads(response["response"])
        return structured_data

    except Exception as e:
        logger.error(f"Failed to execute LLM inference: {e}", exc_info=True)
        # Safe fallback ensures the pipeline continues processing (e.g., generating instrumental stems)
        # even if the LLM crashes or outputs malformed data.
        return _FALLBACK_STRUCTURE
