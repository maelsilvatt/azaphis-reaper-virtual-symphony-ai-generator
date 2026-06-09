import logging
import os
from contextlib import contextmanager
from typing import Generator
from urllib.parse import parse_qs, urlparse

from bs4 import BeautifulSoup
from playwright.sync_api import Route, ViewportSize, sync_playwright, Page

from src.domain.models import Audio, Chord, Song
from src.ports.scraper import ChordScraperPort

logger = logging.getLogger(__name__)

# --- Infrastructure Optimizations ---
_BLOCKED_RESOURCE_TYPES: set[str] = {"font", "image"}
_BROWSER_ARGS: list[str] = ["--no-sandbox", "--disable-setuid-sandbox"]
_VIEWPORT: ViewportSize = {"width": 1280, "height": 800}

# JS snippet to safely extract the exact key from the React application state
_EXTRACT_KEY_SCRIPT = """
() => {
    const el = document.getElementById('chord_key');
    if (el) {
        return el.innerText.replace(/Key:/i, '').trim();
    }
    return 'Not specified';
}
"""


class ChordScraperAdapter(ChordScraperPort):
    """
    Concrete implementation of ChordScraperPort tailored for the Stein Chords ecosystem.
    Controls the SPA state via Playwright, awaiting the direct rendering of the
    requested chord view and extracting rich metadata from the DOM.
    """

    def _intercept_network_traffic(self, route: Route) -> None:
        """Aborts redundant assets (fonts/images) to drastically speed up headless execution."""
        if route.request.resource_type in _BLOCKED_RESOURCE_TYPES:
            return route.abort()
        return route.continue_()

    def _extract_target_song_title(self, url: str) -> str:
        """Extracts the song title or ID from the SPA routing URL parameters."""
        parsed_url = urlparse(url)
        query_params = parse_qs(parsed_url.query)
        song_titles = query_params.get("song")
        return song_titles[0] if song_titles else ""

    def _sanitize_docker_url(self, url: str) -> str:
        """Translates local loopback addresses to the Docker stack DNS namespace."""
        # Fixes routing when the scraper is running inside the internal Docker network
        if (
            os.path.exists("/.dockerenv")
            or "localhost:8080" in url
            or "127.0.0.1:8080" in url
        ):
            return url.replace("localhost:8080", "stein-chords-frontend:8080").replace(
                "127.0.0.1:8080", "stein-chords-frontend:8080"
            )
        return url

    @contextmanager
    def _managed_browser_page(self) -> Generator[Page, None, None]:
        """
        Provides a cleanly managed Playwright Page instance pre-configured with
        network interception and viewport settings, ensuring teardown on exit.
        """
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=_BROWSER_ARGS)
            page = browser.new_page()
            page.set_viewport_size(_VIEWPORT)
            page.context.route("**/*", self._intercept_network_traffic)

            try:
                yield page
            finally:
                browser.close()

    def fetch_chord_by_url(self, url: str) -> Chord:
        """Fallback mechanism to quickly retrieve just the raw chord text block."""
        internal_url = self._sanitize_docker_url(url)

        try:
            with self._managed_browser_page() as page:
                page.goto(internal_url, wait_until="domcontentloaded", timeout=15000)

                # Await the direct rendering of our pre-formatted chord container
                page.wait_for_selector("pre", timeout=5000)

                soup = BeautifulSoup(page.content(), "html.parser")
                pre_tag = soup.find("pre")
                chord_text = pre_tag.get_text() if pre_tag else ""

            return Chord(content=chord_text, is_pdf=False, source_url=url)

        except Exception as e:
            logger.error(
                f"Failed to execute raw text fallback extraction for {url}: {e}",
                exc_info=True,
            )
            return Chord(content="", is_pdf=False, source_url=url)

    def extract_song_details(self, url: str) -> Song:
        """
        Dynamically navigates the Stein Chords SPA, awaits reactive state initialization,
        and extracts the full tree of domain entities (Metadata, Chords, Audio/Video Source).
        """
        internal_url = self._sanitize_docker_url(url)
        target_song = self._extract_target_song_title(url)

        logger.info(
            f"Initiating dynamic SPA extraction. Target: {target_song or 'Active View'}"
        )

        # Default states
        title = "Unknown Title"
        artist = "Unknown Artist"
        video_url = "Not found"
        musical_key = "Not specified"
        chord_text = ""

        try:
            with self._managed_browser_page() as page:
                # 1. Load the App (React will process the query string and auto-route)
                page.goto(internal_url, wait_until="domcontentloaded", timeout=20000)

                # 2. Await the UI shifting into detailed view mode
                page.wait_for_selector("pre, #chord_key", timeout=10000)

                # 3. Surgical Extraction of Reactive Elements
                raw_title = page.locator("h2").first.text_content()
                if raw_title:
                    title = raw_title.strip()
                else:
                    logger.warning(
                        "Page title locator found but contains no text. Defaulting."
                    )

                raw_artist = page.locator('p:has-text("Artist:")').text_content()
                if raw_artist:
                    artist = raw_artist.replace("Artist:", "").strip()

                musical_key = page.evaluate(_EXTRACT_KEY_SCRIPT)

                # The structured body of the chord sheet
                chord_text = page.locator("pre").text_content() or ""

                # Capture the Lyria 3 engine MP4 link directly from the video tag's src attribute
                video_element = page.locator("video")
                if video_element.count() > 0:
                    src_attribute = video_element.evaluate("el => el.src")
                    if src_attribute:
                        video_url = src_attribute
                        logger.info(
                            f"Media engine link extracted from DOM: {video_url}"
                        )

            # --- Hexagonal Domain Entity Assembly ---
            audio = Audio(source_url=video_url)

            if not chord_text:
                logger.warning(
                    "Structured chord text not found in DOM. Executing fallback extraction."
                )
                chord_text = self.fetch_chord_by_url(url).content

            chord = Chord(content=chord_text, is_pdf=False, source_url=url)

            return Song(
                title=title,
                artist=artist,
                chord=chord,
                audio=audio,
                original_key=musical_key,
                category=None,
            )

        except Exception as e:
            logger.error(
                f"Fatal error during adapter state-scraping execution: {e}",
                exc_info=True,
            )
            return Song(
                title=target_song if target_song else "Unknown Title",
                artist="Unknown Artist",
                chord=Chord(content="", is_pdf=False, source_url=url),
                audio=Audio(source_url="Not found"),
                original_key="Not specified",
                category=None,
            )
