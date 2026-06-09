import logging
from contextlib import contextmanager
from typing import Generator

from playwright.sync_api import PdfMargins, ViewportSize, sync_playwright, Page
from src.ports.pdf import PdfGeneratorPort

logger = logging.getLogger(__name__)

# --- Rendering Configurations ---
_BROWSER_ARGS = ["--no-sandbox", "--disable-setuid-sandbox"]
_VIEWPORT: ViewportSize = {
    "width": 1200,
    "height": 1600,
}  # Vertical aspect ratio to accurately simulate an A4 sheet

_PDF_MARGINS: PdfMargins = {
    "top": "1.5cm",
    "bottom": "1.5cm",
    "left": "1.5cm",
    "right": "1.5cm",
}

# --- JavaScript Injection Payload ---
_CLEANUP_DOM_SCRIPT = """
() => {
    // 1. Remove global SPA navigation elements
    document.querySelectorAll('aside, header, footer').forEach(el => el.style.display = 'none');

    // 2. Hide interactive UI buttons (e.g., 'Back to Catalog')
    Array.from(document.querySelectorAll('button'))
        .filter(b => b.innerText && b.innerText.includes('Back to Catalog'))
        .forEach(b => b.style.display = 'none');

    // 3. Remove the floating video player to prevent print overlay issues
    const videoWrapper = document.querySelector('div.fixed.bottom-6.right-6');
    if (videoWrapper) videoWrapper.style.display = 'none';

    // 4. Expand the chord sheet to fill the printed page, removing visual framing
    const sheetContainer = document.querySelector('div.max-w-3xl');
    if (sheetContainer) {
        Object.assign(sheetContainer.style, {
            maxWidth: '100%',
            width: '100%',
            border: 'none',
            boxShadow: 'none',
            padding: '0',
            margin: '0'
        });
    }

    // 5. Override CSS height locks to prevent content from being truncated during PDF pagination
    document.querySelectorAll('.h-screen, main, .overflow-y-auto').forEach(el => {
        el.style.height = 'auto';
        el.style.overflow = 'visible';
    });
}
"""


class SteinChordsPdfAdapter(PdfGeneratorPort):
    """
    Concrete implementation of PdfGeneratorPort tailored for the Stein Chords platform.
    Navigates the SPA, waits for the reactive state to mount the chord view,
    strips interactive UI elements, and renders a clean PDF document.
    """

    @contextmanager
    def _managed_browser_page(self) -> Generator[Page, None, None]:
        """Ensures the browser instance is safely managed and resources are freed upon exit."""
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=_BROWSER_ARGS)
            try:
                page = browser.new_page()
                page.set_viewport_size(_VIEWPORT)
                yield page
            finally:
                browser.close()

    def generate_from_url(self, url: str) -> bytes:
        logger.info(f"Initiating PDF compile engine for URL: {url}")

        try:
            with self._managed_browser_page() as page:
                # Load the application and allow the SPA router to mount the requested view
                page.goto(url, wait_until="domcontentloaded", timeout=20000)

                # Await the core pre-formatted chord block to ensure data is fully populated
                page.wait_for_selector("pre", timeout=10000)

                # Execute surgical layout cleanup, leaving only the printable chord sheet
                page.evaluate(_CLEANUP_DOM_SCRIPT)

                # Strategic brief pause to allow fonts and layout recalculations to stabilize
                page.wait_for_timeout(500)

                pdf_bytes = page.pdf(
                    format="A4",
                    print_background=True,  # Preserves the subtle background color of the chord box
                    margin=_PDF_MARGINS,
                )

                logger.info(
                    "PDF document successfully compiled into memory without disk artifacts."
                )
                return pdf_bytes

        except Exception as e:
            logger.error(
                f"Failed to generate in-memory PDF for application URL: {url}.",
                exc_info=True,
            )
            raise RuntimeError(f"Playwright PDF adapter internal failure: {e}") from e
