import asyncio
import io

from PIL import Image
from playwright.async_api import async_playwright
import gzip
from worker.logic.globals import Globals

from worker.logic.config import Config
from worker.logic.website_similarity.similarity_policy import FULL_PAGE, VIEWPORT, WAIT_UNTIL
from shared.persistence.objects import ScrapeResult
from shared.logic.logger import LogLevel


class WebsiteRenderer:
    _playwright = None
    _browser = None
    _lock = asyncio.Lock()

    async def _ensure_browser(self):
        if self._browser is None:
            async with self._lock:
                if self._browser is None:
                    self._playwright = await async_playwright().start()
                    self._browser = await self._playwright.chromium.launch(
                        headless=True,
                        args=[
                            "--disable-web-security",
                            "--disable-features=IsolateOrigins,site-per-process",
                        ],
                    )
        return self._browser

    async def render_to_image(self, scrape: ScrapeResult) -> Image.Image:
        browser = await self._ensure_browser()
        context = await browser.new_context(
            viewport=VIEWPORT,
            device_scale_factor=1,
            bypass_csp=True,
        )
        page = await context.new_page()
        try:
            html_content = gzip.decompress(scrape.html_blob).decode("utf-8")
            await page.emulate_media(reduced_motion="reduce")
            try:
                await page.set_content(html_content, wait_until=WAIT_UNTIL, timeout=Config.SCRAPER_FETCH_TIMEOUT_MS)
            except Exception as e:
                Globals.LOGGER.log_all(
                    "worker/website_similarity",
                    LogLevel.WARN,
                    f"Website render failed to wait for load state: {e}",
                )
            png_bytes = await page.screenshot(full_page=FULL_PAGE, type="png", timeout=Config.SCRAPER_FETCH_TIMEOUT_MS)
            return Image.open(io.BytesIO(png_bytes)).convert("RGB")
        finally:
            await context.close()
