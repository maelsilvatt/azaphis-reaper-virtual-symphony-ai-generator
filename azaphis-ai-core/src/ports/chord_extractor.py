from abc import ABC, abstractmethod


class ChordExtractorPort(ABC):
    """
    Outbound port defining the contract for extracting chord text from PDF documents.

    This interface abstracts the underlying extraction mechanism (e.g., AI vision models,
    OCR, or programmatic PDF parsers), allowing the application's core domain to
    remain agnostic of the specific extraction technology.
    """

    @abstractmethod
    def extract_from_pdf(self, pdf_bytes: bytes) -> str:
        """
        Analyzes the provided PDF bytes and extracts the musical chords and lyrics as text.

        Business Rule:
        The returned string must format the extracted chords within brackets (e.g., "[C] [Am]")
        placed inline with the lyrics to facilitate downstream processing and Telegram formatting.

        Args:
            pdf_bytes (bytes): The raw byte content of the generated chord PDF.

        Returns:
            str: The extracted song lyrics with inline chords.
        """
        pass
