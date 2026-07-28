from typing import List, Optional

from shared.persistence.objects import SimilarityResult, ScrapeResult
from worker.logic.score.scorerBase import ScorerBase


class WebsiteSimilarityScore(ScorerBase):
    def __init__(self, similarity_results: Optional[List[SimilarityResult]] = None):
        self._similarity_results = similarity_results

    async def score_url(
        self,
        domain: str,
        scrape: ScrapeResult,
        scripts: List[str] = None,
    ) -> float:
        results = self._similarity_results or []

        if not results:
            return 0.0

        if len(results) == 1:
            return results[0].website_similarity / 100.0

        max_score = max(result.website_similarity for result in results)
        return max_score / 100.0
