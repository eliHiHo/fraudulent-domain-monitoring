"""
Score formula:
    total = (malicious + suspicious + harmless)
    ((malicious/total) + 0.75 * (suspicious/total))**a# a: a value between 0 and 1

    0.0 = fully clean, 1.0 = fully malicious.
    Returns None if the URL could not be scored (API error, timeout, etc.).
"""

from worker.logic.score.scorerBase import ScorerBase, ScrapeResult, List
from worker.logic.globals import Globals
from shared.logic.logger import LogLevel
import os
import vt
import traceback
import asyncio


class VirusTotalScore(ScorerBase):
    def __init__(self):
        self.API_KEY = os.environ["VT_API_KEY"]

    def _compute_score(self, stats: dict) -> float:
        malicious = stats.get("malicious", 0)  # harmful
        suspicious = stats.get("suspicious", 0)  # could be harmful
        harmless = stats.get("harmless", 0)  # fine
        # self.undetected  = stats.get("undetected", 0)   #scanner has no opinion (not used)
        total = malicious + suspicious + harmless
        if total == 0:
            return 0
        a = 0.2  # used to make low scores higher (if we have 2 malicious reports we want to get a high score)
        return ((malicious / total) + 0.75 * (suspicious / total)) ** a

    async def score_url(
        self,
        domain: str,
        scrape: ScrapeResult,
        scripts: List[str] = None,
    ) -> float:
        try:
            if not domain.startswith("http://") and not domain.startswith("https://"):
                domain = "http://" + domain
            async with asyncio.timeout(5):
                async with vt.Client(self.API_KEY, timeout=5) as client:
                    analysis = await client.scan_url_async(domain, wait_for_completion=True)
                    analysis_result = await client.get_object_async(
                        f"/analyses/{analysis.id}"
                    )
                    stats = analysis_result.stats
                    score = self._compute_score(stats)
                    return score
        except Exception:
            Globals.LOGGER.log_order(
                "worker/score/virustotal",
                LogLevel.FAIL,
                traceback.format_exc(),
            )
            raise
