import logging
from typing import Optional

from src.domain.models import Chord, Song
from src.ports.audio import AudioDownloaderPort
from src.ports.chord_extractor import ChordExtractorPort
from src.ports.database import MusicRepositoryPort
from src.ports.pdf import PdfGeneratorPort
from src.ports.queue import JobQueuePort
from src.ports.scraper import ChordScraperPort

logger = logging.getLogger(__name__)


class ProcessSongUseCase:
    def __init__(
        self,
        scraper: ChordScraperPort,
        repository: MusicRepositoryPort,
        queue: JobQueuePort,
        audio_downloader: AudioDownloaderPort,
        pdf_generator: PdfGeneratorPort,
        chord_extractor: ChordExtractorPort,
    ):
        self.scraper = scraper
        self.repository = repository
        self.queue = queue
        self.audio_downloader = audio_downloader
        self.pdf_generator = pdf_generator
        self.chord_extractor = chord_extractor

    def execute(
        self,
        url: str,
        target_channel: str,
        requested_key: Optional[str],
        is_vs_only: bool,
    ) -> Song:
        logger.info(f"Processing song request for URL: {url}")

        # 1. Scrape foundational data (Title, Artist, Original Key, Video Link)
        song: Song = self.scraper.extract_song_details(url)

        # Map the destination channel as the song's catalog category
        song.category = target_channel

        # Establish the target performance key. Defaults to original if no transposition is requested.
        original_key = getattr(song, "original_key", "Not specified")
        song.choir_key = requested_key if requested_key else original_key

        # Visually indicate transposed keys in the title for UI clarity
        if requested_key:
            song.title = f"{song.title} ({requested_key})"

        # 2. Generate PDF document in-memory
        pdf_bytes = self.pdf_generator.generate_from_url(url)

        # 3. Dynamic Chord Extraction
        # Extract raw chord text directly from the PDF bytes to guarantee the text matches the sheet music layout.
        chord_text = self.chord_extractor.extract_from_pdf(pdf_bytes)

        # Bind the generated assets to the domain entity
        song.chord = Chord(content=pdf_bytes, is_pdf=True, source_url=url)

        # Attach text dynamically as metadata. This design prevents bloating the
        # base Chord model while allowing downstream consumer handlers to present the text payload.
        song.chord.metadata_text = chord_text

        # 4. Download Reference Audio
        # Safe check accounts for platform-specific fallback flags ("Não encontrado" -> "Not found")
        invalid_url_flags = (None, "", "Não encontrado", "Not found")
        if song.audio and song.audio.source_url not in invalid_url_flags:
            audio_bytes = self.audio_downloader.download_by_url(song.audio.source_url)
            song.audio.content = audio_bytes
            logger.info(
                "Reference audio bytes successfully attached to the domain model."
            )

        # 5. Conditional Persistence
        # If the user only requested a Backing Track (VS), database insertion is skipped
        # to avoid polluting the catalog with ad-hoc or single-use orchestration tasks.
        # Note: The initial repository save occurs here; the inbound handler updates the record with the target message ID later.
        if not is_vs_only:
            self.repository.save(song)

        return song
