from abc import ABC, abstractmethod


class AudioDownloaderPort(ABC):
    """
    Outbound port that defines the contract for audio downloading operations.

    This interface isolates the core domain and use cases from specific
    infrastructure implementations or third-party libraries (e.g., yt-dlp, APIs),
    ensuring the application remains loosely coupled and easily testable.
    """

    @abstractmethod
    def download_by_url(self, url: str) -> bytes:
        """
        Fetches media from the provided URL and extracts the raw audio.

        Args:
            url (str): The target URL of the video or audio source.

        Returns:
            bytes: The raw byte content of the processed audio file (e.g., m4a, mp3).
        """
        pass
