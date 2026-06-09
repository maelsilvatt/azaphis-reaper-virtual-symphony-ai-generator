from abc import ABC, abstractmethod

from src.domain.models import Chord, Song


class ChordScraperPort(ABC):
    """
    Outbound port defining the contract for web scraping operations.

    This interface decouples the core domain from the structural volatility of
    third-party websites. It ensures that if the target website's
    DOM structure changes, only the concrete adapter needs to be updated, leaving
    the core use cases unaffected.
    """

    @abstractmethod
    def fetch_chord_by_url(self, url: str) -> Chord:
        """
        Extracts the chord sheet data from a direct URL.

        Args:
            url (str): The web address of the chord sheet.

        Returns:
            Chord: The domain entity containing the chord content (text or PDF format).
        """
        pass

    @abstractmethod
    def extract_song_details(self, url: str) -> Song:
        """
        Scrapes comprehensive song metadata from a source URL to build a base domain entity.

        Business Rule:
        This method is responsible for gathering foundational data such as Title,
        Artist, Original Key, and any available Video/Audio links before heavy
        processing (e.g., PDF generation, AI extraction) occurs.

        Args:
            url (str): The web address of the target song.

        Returns:
            Song: A partially populated Song entity representing the scraped metadata.
        """
        pass
