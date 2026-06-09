import asyncio
import logging
import re
from typing import cast
import unicodedata

import libsql_client as libsql

import config
from src.domain.models import Audio, Chord, Song
from src.ports.database import MusicRepositoryPort

logger = logging.getLogger(__name__)

# --- Pre-defined SQL Queries ---
_CREATE_TABLE_QUERY = """
    CREATE TABLE IF NOT EXISTS songs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        search_name TEXT,
        display_name TEXT,
        category TEXT,
        message_id INTEGER
    );
"""

_CREATE_INDEX_QUERY = """
    CREATE INDEX IF NOT EXISTS idx_songs_search_name ON songs (search_name);
"""

_CHECK_EXISTS_QUERY = "SELECT id FROM songs WHERE search_name = ?"

_UPDATE_SONG_QUERY = """
    UPDATE songs 
    SET display_name = ?, category = ?, message_id = ?
    WHERE id = ?
"""

_INSERT_SONG_QUERY = """
    INSERT INTO songs (search_name, display_name, category, message_id) 
    VALUES (?, ?, ?, ?)
"""

_FIND_BY_ID_QUERY = (
    "SELECT id, display_name, category, message_id FROM songs WHERE id = ?"
)

_FUZZY_SEARCH_QUERY = (
    "SELECT id, display_name, category, message_id FROM songs WHERE search_name LIKE ?"
)


class TursoDbAdapter(MusicRepositoryPort):
    """
    Infrastructure adapter for the Turso (libsql) database.

    Implements the MusicRepositoryPort to ensure the domain remains fully decoupled
    from underlying database technologies and network topologies.
    """

    def __init__(self, db_url: str, auth_token: str):
        """Initializes the client, forcibly routing over HTTP/HTTPS to bypass restrictive firewalls."""
        db_url = db_url.strip("\"' ")
        auth_token = auth_token.strip("\"' ")

        # Sanitize legacy or misconfigured URL formats
        db_url = db_url.replace(".aws-us-east-1", "")

        if db_url.startswith("libsql://"):
            db_url = db_url.replace("libsql://", "https://")
        elif not db_url.startswith(("https://", "http://")):
            db_url = f"https://{db_url}"

        logger.info(f"Connecting to Turso via Secure HTTP: {db_url}")
        self.client = libsql.create_client(url=db_url, auth_token=auth_token)
        self.loop = asyncio.get_running_loop()

    def _normalize_text(self, text: str) -> str:
        """
        Removes accents, punctuation, and extraneous spaces to enable
        highly tolerant approximate searches (Fuzzy Matching).
        """
        if not text:
            return ""

        decomposed_text = unicodedata.normalize("NFD", text)
        no_accents = "".join(
            c for c in decomposed_text if unicodedata.category(c) != "Mn"
        )
        clean_text = re.sub(r"[^\w\s]", " ", no_accents)

        return " ".join(clean_text.lower().split())

    def _generate_sharing_link(self, message_id: int | None) -> str:
        """
        Constructs a native Telegram deep-link for a specific message payload.
        Abstracts the requirement to strip supergroup prefixes (-100).
        """
        if not message_id:
            return "#"
        clean_chat_id = str(config.CHAT_ID).replace("-100", "")
        return f"https://t.me/c/{clean_chat_id}/{message_id}"

    def _execute_sync(self, query: str, params: list | None = None) -> libsql.ResultSet:
        """
        Private bridging helper. Safely executes async database calls from synchronous
        Telegram handler threads without blocking or deadlocking the main event loop.
        """
        params = params or []
        coroutine = self.client.execute(query, params)
        future = asyncio.run_coroutine_threadsafe(coroutine, self.loop)
        return future.result()

    async def run_self_test(self) -> None:
        """Executes a lightweight query to validate credentials during application bootstrap."""
        try:
            logger.info("Executing credentials self-test (SELECT 1)...")
            result = await self.client.execute("SELECT 1;")
            if result.rows:
                logger.info(
                    "Self-test successful. Database is responsive and authenticated."
                )
        except Exception as e:
            logger.critical(
                f"Self-test failed. Invalid HTTP URL or Auth Token: {e}", exc_info=True
            )
            raise RuntimeError(f"Database authentication failure: {e}") from e

    async def initialize_database(self) -> None:
        """Idempotently provisions the required tables and indexes."""
        logger.info("Verifying database schema infrastructure...")
        try:
            await self.client.execute(_CREATE_TABLE_QUERY)
            await self.client.execute(_CREATE_INDEX_QUERY)
            logger.info("Database schema verified and ready for operations.")
        except Exception as e:
            logger.critical(f"Failed to provision database schema: {e}", exc_info=True)
            raise RuntimeError(f"Database schema initialization failure: {e}") from e

    def save(self, song: Song) -> Song:
        logger.info(f"Persisting song entity to Turso: {song.title}")

        # RESOLUÇÃO DO PONTO CEGO:
        # Tenta ler 'key', se não existir vai para o tom do coro mapeado pelo use case,
        # senão vai para o tom original extraído pelo scraper.
        resolved_key = (
            getattr(song, "key", None)
            or getattr(song, "choir_key", None)
            or getattr(song, "original_key", "Not specified")
        )

        # 1. Construct the standardized display name for UI rendering
        if song.artist and song.artist != "Unknown Artist":
            display_name = f"{song.title} - {song.artist} - Key: {resolved_key}"
        else:
            display_name = f"{song.title} - Key: {resolved_key}"

        # 2. Normalize text for future search indexing
        search_name = self._normalize_text(display_name)

        category = song.category or "jovens"
        message_id = song.message_id or 0

        try:
            # 3. UPSERT STRATEGY: Check for an existing normalized record to prevent duplicates
            check_result = self._execute_sync(_CHECK_EXISTS_QUERY, [search_name])

            if check_result.rows:
                song_id = str(check_result.rows[0][0])
                logger.info(
                    f"Existing match found (ID: {song_id}). Executing update..."
                )

                self._execute_sync(
                    _UPDATE_SONG_QUERY, [display_name, category, message_id, song_id]
                )
                song.id = song_id
                logger.info(
                    f"Song entity successfully updated in Turso (ID: {song.id})."
                )

            else:
                logger.info("No match found. Inserting new entity into database...")
                insert_result = self._execute_sync(
                    _INSERT_SONG_QUERY,
                    [search_name, display_name, category, message_id],
                )

                # libsql returns last_insert_rowid dynamically
                song.id = str(getattr(insert_result, "last_insert_rowid", "0"))
                logger.info(
                    f"New song entity successfully created in Turso (ID: {song.id})."
                )

            return song

        except Exception as e:
            logger.error(f"Transaction error during save operation: {e}", exc_info=True)
            raise RuntimeError(f"Turso data layer failure: {e}") from e

    def find_by_id(self, song_id: str) -> Song | None:
        logger.info(f"Retrieving song by ID: {song_id}")

        try:
            result = self._execute_sync(_FIND_BY_ID_QUERY, [song_id])
            if not result.rows:
                return None

            row = result.rows[0]
            message_id = cast(int, row[3])
            sharing_link = self._generate_sharing_link(message_id)

            return Song(
                id=str(row[0]),
                title=cast(
                    str, row[1]
                ),  # Reusing full display_name for standard UI presentation
                artist="",
                category=cast(str, row[2]),
                message_id=message_id,
                sharing_link=sharing_link,
                chord=Chord(content="", is_pdf=False),
                audio=Audio(),
            )

        except Exception as e:
            logger.error(f"Error retrieving song ID {song_id}: {e}", exc_info=True)
            raise RuntimeError(f"Turso query failure: {e}") from e

    def fuzzy_search(self, query: str) -> list[Song]:
        normalized_query = self._normalize_text(query)
        logger.info(f"Executing approximate matching search for: '{normalized_query}'")

        try:
            result = self._execute_sync(_FUZZY_SEARCH_QUERY, [f"%{normalized_query}%"])
            songs = []

            for row in result.rows:
                message_id = cast(int, row[3])
                sharing_link = self._generate_sharing_link(message_id)

                songs.append(
                    Song(
                        id=str(row[0]),
                        title=cast(str, row[1]),
                        artist="",
                        category=cast(str, row[2]),
                        message_id=message_id,
                        sharing_link=sharing_link,
                        chord=Chord(content="", is_pdf=False),
                        audio=Audio(),
                    )
                )
            return songs

        except Exception as e:
            logger.error(f"Error executing fuzzy search in Turso: {e}", exc_info=True)
            raise RuntimeError(f"Turso approximate search failure: {e}") from e
