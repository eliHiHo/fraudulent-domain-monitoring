import asyncio
import traceback
from collections import OrderedDict
from typing import List, Optional, Tuple

from shared.logic.logger import LogLevel
from shared.persistence.objects import ScrapeResult, SimilarityResult
from worker.logic.globals import Globals
from worker.logic.website_similarity.scorers.histogram_scorer import HistogramScorer
from worker.logic.website_similarity.scorers.p_hash_scorer import PHashScorer
from worker.logic.website_similarity.scorers.ssim_scorer import SSIMScorer
from worker.logic.website_similarity.similarity_policy import (
    SSIM_MAX_CONCURRENCY,
    SSIM_STORE_THRESHOLD,
    STAGE1_THRESHOLD,
    STAGE1_WEIGHTS,
    TRUSTED_CACHE_MAX_ENTRIES,
)
from worker.logic.website_similarity.website_renderer import WebsiteRenderer


_trusted_image_cache: OrderedDict[int, object] = OrderedDict()
_cache_lock = asyncio.Lock()


class WebsiteSimilarityHandler:
    def __init__(self):
        self.renderer = WebsiteRenderer()
        self.phash = PHashScorer()
        self.histogram = HistogramScorer()
        self.ssim = SSIMScorer()

    async def _get_cached_trusted_image(self, trusted_scrape: ScrapeResult):
        if trusted_scrape.id is None:
            return await self.renderer.render_to_image(trusted_scrape)

        async with _cache_lock:
            cached = _trusted_image_cache.get(trusted_scrape.id)
            if cached is not None:
                _trusted_image_cache.move_to_end(trusted_scrape.id)
                return cached

        image = await self.renderer.render_to_image(trusted_scrape)

        async with _cache_lock:
            _trusted_image_cache[trusted_scrape.id] = image
            _trusted_image_cache.move_to_end(trusted_scrape.id)
            if len(_trusted_image_cache) > TRUSTED_CACHE_MAX_ENTRIES:
                _trusted_image_cache.popitem(last=False)

        return image

    def _stage1_score(self, phash_sim: float, hist_sim: float) -> float:
        return (STAGE1_WEIGHTS["p_hash"] * phash_sim) + (
            STAGE1_WEIGHTS["histogram"] * hist_sim
        )

    async def compare_with_trusted(
        self, scrape: ScrapeResult
    ) -> List[SimilarityResult]:
        trusted_scrapes = Globals.DB.get_recent_trustworthy_scrapes()
        if not trusted_scrapes:
            return []

        try:
            current_image = await self.renderer.render_to_image(scrape)
        except Exception:
            Globals.LOGGER.log_all(
                "worker/website_similarity",
                LogLevel.FAIL,
                f"Render current page failed: {traceback.format_exc()}",
            )
            return []

        candidates: List[Tuple[ScrapeResult, object]] = []

        for trusted_scrape in trusted_scrapes:
            try:
                trusted_image = await self._get_cached_trusted_image(trusted_scrape)
            except Exception:
                Globals.LOGGER.log_all(
                    "worker/website_similarity",
                    LogLevel.FAIL,
                    f"Render trusted page failed ({trusted_scrape.url}): {traceback.format_exc()}",
                )
                continue

            phash_ok = True
            hist_ok = True
            phash_sim = 0.0
            hist_sim = 0.0

            try:
                phash_sim = self.phash.score(current_image, trusted_image)
            except Exception:
                phash_ok = False
                Globals.LOGGER.log_all(
                    "worker/website_similarity",
                    LogLevel.FAIL,
                    f"pHash failed ({trusted_scrape.url}): {traceback.format_exc()}",
                )

            try:
                hist_sim = self.histogram.score(current_image, trusted_image)
            except Exception:
                hist_ok = False
                Globals.LOGGER.log_all(
                    "worker/website_similarity",
                    LogLevel.FAIL,
                    f"Histogram failed ({trusted_scrape.url}): {traceback.format_exc()}",
                )

            if not phash_ok or not hist_ok:
                Globals.LOGGER.log_all(
                    "worker/website_similarity",
                    LogLevel.FAIL,
                    f"Stage-1 failed ({trusted_scrape.url}), running SSIM anyway",
                )
                candidates.append((trusted_scrape, trusted_image))
                continue

            stage1_score = self._stage1_score(phash_sim, hist_sim)
            Globals.LOGGER.log_all(
                "worker/website_similarity",
                LogLevel.DEBUG,
                f"Stage-1 score {stage1_score:.3f} for {trusted_scrape.url}",
            )

            if stage1_score > STAGE1_THRESHOLD:
                candidates.append((trusted_scrape, trusted_image))

        if not candidates:
            return []

        semaphore = asyncio.Semaphore(SSIM_MAX_CONCURRENCY)

        async def run_ssim(
            trusted_scrape: ScrapeResult, trusted_image
        ) -> Optional[SimilarityResult]:
            async with semaphore:
                score = self.ssim.score(current_image, trusted_image)
                if score >= SSIM_STORE_THRESHOLD:
                    return SimilarityResult(
                        url_similarity=0,
                        website_similarity=int(score * 100),
                        id2=trusted_scrape.id,
                        id1=None,
                    )
            return None

        results = await asyncio.gather(
            *[run_ssim(scrape, image) for scrape, image in candidates]
        )

        return [res for res in results if res is not None]
