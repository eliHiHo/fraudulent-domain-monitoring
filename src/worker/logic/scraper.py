from playwright._impl._errors import TimeoutError
from typing import List, Tuple

from shared.persistence.objects import ScrapeResult
from playwright.async_api import async_playwright
from worker.logic.config import Config
from worker.logic.globals import Globals
from shared.logic.logger import LogLevel
import asyncio
import gzip
import aiohttp


class Scraper:
    async def open(self):
        self.playwright = await async_playwright().start()
        self.browser = await self.playwright.chromium.launch_persistent_context(
            "/tmp/playwright",
            headless=True,
            args=[
                "--disable-web-security",
                "--disable-features=IsolateOrigins,site-per-process",
            ],
            bypass_csp=True,
        )

    async def close(self):
        await self.browser.close()

    async def _fetch_external_scripts(self, urls: List[str]) -> List[str]:
        scripts = []

        timeout = aiohttp.ClientTimeout(total=5)

        Globals.LOGGER.log_all(
            "worker/scraper", LogLevel.DEBUG, f"Fetching {len(urls)} external scripts"
        )

        async with aiohttp.ClientSession(timeout=timeout) as session:
            for url in urls:
                try:
                    async with session.get(url) as resp:
                        if resp.status != 200:
                            Globals.LOGGER.log_all(
                                "worker/scraper",
                                LogLevel.DEBUG,
                                f"Script fetch failed ({resp.status}): {url}",
                            )
                            continue

                        text = await resp.text()

                        if not text.strip():
                            Globals.LOGGER.log_all(
                                "worker/scraper",
                                LogLevel.DEBUG,
                                f"Empty script received: {url}",
                            )
                            continue

                        scripts.append(text)

                        Globals.LOGGER.log_all(
                            "worker/scraper",
                            LogLevel.DEBUG,
                            f"Script fetched successfully: {url} ({len(text)} bytes)",
                        )

                except asyncio.TimeoutError:
                    Globals.LOGGER.log_all(
                        "worker/scraper",
                        LogLevel.DEBUG,
                        f"Timeout fetching script: {url}",
                    )

                except Exception as e:
                    Globals.LOGGER.log_all(
                        "worker/scraper",
                        LogLevel.DEBUG,
                        f"Error fetching script {url}: {type(e).__name__} - {e}",
                    )

        Globals.LOGGER.log_all(
            "worker/scraper",
            LogLevel.DEBUG,
            f"External scripts fetched: {len(scripts)}",
        )

        return scripts

    async def scrape_url(self, domain: str) -> Tuple[ScrapeResult, List[str]]:
        visiturl = domain
        if not visiturl.startswith("http://") and not visiturl.startswith("https://"):
            visiturl = "http://" + visiturl

        Globals.LOGGER.log_all("worker/scraper", LogLevel.INFO, "Scraping " + domain)

        page = await self.browser.new_page()
        page.on(
            "console",
            lambda msg: Globals.LOGGER.log_all(
                "worker/scraper", LogLevel.DEBUG, f"PAGE LOG: {msg.text}"
            ),
        )
        page.on(
            "pageerror",
            lambda msg: Globals.LOGGER.log_all(
                "worker/scraper", LogLevel.DEBUG, f"PAGE LOG: {msg}"
            ),
        )

        try:
            resp = await page.goto(
                visiturl,
                wait_until="load",
                timeout=Config.SCRAPER_FETCH_TIMEOUT_MS,
            )
            if not resp or resp.status > 299 or resp.status < 200:
                raise ValueError(f"Received non-2xx response code {resp.status}")
        except TimeoutError:
            raise ValueError(
                f"Request timed out after {Config.SCRAPER_FETCH_TIMEOUT_MS}ms"
            )
        await page.wait_for_timeout(5000)

        Globals.LOGGER.log_all("worker/scraper", LogLevel.DEBUG, "Loading finished")

        inline_scripts = await page.evaluate("""
            () => Array.from(document.scripts)
                .map(s => s.textContent || "")
                .filter(s => s.trim().length > 0)
        """)

        script_urls = await page.evaluate("""
            () => Array.from(document.scripts)
                .map(s => s.src)
                .filter(src => src && src.length > 0)
        """)

        Globals.LOGGER.log_all(
            "worker/scraper",
            LogLevel.DEBUG,
            f"Inline scripts: {len(inline_scripts)} | External scripts: {len(script_urls)}",
        )

        external_scripts = await self._fetch_external_scripts(script_urls)

        scripts = list(set(inline_scripts + external_scripts))

        Globals.LOGGER.log_all(
            "worker/scraper", LogLevel.DEBUG, f"Total unique scripts: {len(scripts)}"
        )

        await page.evaluate("""
            (async () => {
                // disable JS execution inside dump
                const meta = document.createElement('meta');
                meta.httpEquiv = 'Content-Security-Policy';
                meta.content = "script-src 'none'";
                let head = document.getElementsByTagName("head")[0];
                head.insertBefore(meta, head.firstChild);

                // inline all CSS
                const links = document.querySelectorAll("link[rel=stylesheet]");
                for (const ss of links) {
                    const resp = await fetch(ss.href);
                    if (!resp.ok)
                        console.log("Failed to obtain CSS at " + ss.href + " -- " + resp.status)
                    else {
                        const css = await resp.text();
                        const style = document.createElement("style");
                        style.type = "text/css";
                        style.textContent = css;
                        document.head.appendChild(style);
                        ss.remove()
                    }
                }

                ///////////////////////////////////////////////////

                async function blobToBase64(blob) {
                    return new Promise((resolve, reject) => {
                        const reader = new FileReader();
                        reader.onloadend = () => resolve(reader.result);
                        reader.onerror = reject;
                        reader.readAsDataURL(blob);
                    });
                }

                // Image compression is disabled because it can crash for some inputs.
                async function compressImage(b64img) {
                    return new Promise((resolve, reject) => {
                        const image = new Image();
                        image.crossOrigin = "anonymous";
                        image.onload = () => {
                          const canvas = document.createElement('canvas');
                          canvas.width = image.naturalWidth;
                          canvas.height = image.naturalHeight;
                          canvas.getContext('2d').drawImage(image, 0, 0);
                          resolve(canvas.toDataURL('image/webp', 0.5));
                        };
                        image.src = b64img;
                    });
                }

                // inline all images
                const imgs = document.querySelectorAll("img");
                for (const img of imgs) {
                    const resp = await fetch(img.src);
                    if (!resp.ok)
                        console.log("Failed to obtain image at " + img.src + " -- " + resp.status)
                    else {
                        //const b64 = await blobToBase64(await resp.blob());
                        //img.src = await compressImage(b64);
                        img.src = await blobToBase64(await resp.blob());
                    }
                }

                // remove picture sources overriding inlined pictures
                const imgsrc = document.querySelectorAll("picture > source");
                imgsrc.forEach(src => src.remove())

                // inline canvases
                const canvases = document.querySelectorAll("canvas");
                for (canvas of canvases) {
                    const img = document.createElement("img");
                    // img.src = await compressImage(canvas.toDataURL());
                    img.src = canvas.toDataURL();

                    for (let attr of canvas.attributes) {
                        img.setAttribute(attr.name, attr.value);
                    }

                    canvas.replaceWith(img);
                }
            })()
        """)

        Globals.LOGGER.log_all("worker/scraper", LogLevel.INFO, "Saving result")
        scrape_result = ScrapeResult(
            domain, gzip.compress(bytes(await page.content(), "utf-8"))
        )
        return scrape_result, scripts
