from abc import ABC, abstractmethod

from src.domain.models import Song


class MusicRepositoryPort(ABC):
    """
    Outbound port defining the contract for data persistence operations.

    This interface decouples the core domain and use cases from the underlying
    database technology (e.g., Turso, SQLite, PostgreSQL). This ensures the
    repository implementation can be swapped, scaled, or mocked for testing
    without requiring any modifications to the core business logic.
    """

    @abstractmethod
    def save(self, song: Song) -> Song:
        """
        Persists a new song entity into the database.

        Args:
            song (Song): The domain entity to be saved.

        Returns:
            Song: The saved entity, updated with its newly generated database ID.
        """
        pass

    @abstractmethod
    def find_by_id(self, song_id: str) -> Song | None:
        """
        Retrieves a specific song entity by its unique database identifier.

        Args:
            song_id (str): The primary key or unique identifier of the song.

        Returns:
            Song | None: The requested domain entity, or None if the record does not exist.
        """
        pass

    @abstractmethod
    def fuzzy_search(self, query: str) -> list[Song]:
        """
        Searches the catalog using approximate string matching algorithms.

        Business Rule:
        This search mechanism is intentionally fuzzy to accommodate typos, missing
        accents, and variations in human input commonly found in requested setlists.

        Args:
            query (str): The raw search string provided by the user or extracted from a setlist.

        Returns:
            list[Song]: A list of potential domain entity matches, typically ordered by confidence/relevance.
        """
        pass
