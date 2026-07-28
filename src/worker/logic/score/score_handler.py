from shared.persistence.objects import ScoreResult, ScrapeResult, ComponentResult
from worker.logic.score.virustotal_score import VirusTotalScore
from worker.logic.score.jsEntropy_score import JSEntropyScore
from worker.logic.score.domain_score import DomainScore
from worker.logic.score.website_similarity_score import WebsiteSimilarityScore
from worker.logic.globals import Globals
from worker.logic.config import Config
from shared.logic.logger import LogLevel
from typing import List, Optional
import asyncio

async def create_score(
    domain: str,
    scrape: ScrapeResult,
    scripts: List[str],
    order_id: int,
    similarity_results: Optional[list] = None,

) -> ScoreResult:
    is_trustworthy = Globals.DB.get_order(order_id).is_trustworthy

    component_scores: List[ComponentResult] = []
    scorers = [
        (VirusTotalScore(), Config.WEIGHT_VIRUSTOTAL),
        (DomainScore(), Config.WEIGHT_DOMAIN_SCORE),
        (JSEntropyScore(), Config.WEIGHT_JSENTROPY),
        (WebsiteSimilarityScore(similarity_results), Config.WEIGHT_WEBSITE_SIMILARITY),
    ]

    async def async_score_noisy(scorer, weight):
        try:
            new_score = await scorer.score_url(domain, scrape, scripts)
        except Exception as e:
            new_score = Config.OUTPUT_SCORER_ERROR
            Globals.LOGGER.log_all("worker/score", LogLevel.DEBUG,
                                   f"{scorer.__class__.__name__} failed: "
                                   f"{type(e).__name__}: {repr(e)}"
                                   )

        component_scores.append(ComponentResult(scorer.__class__.__name__, new_score * 100))
        Globals.LOGGER.log_all(
            "worker/score",
            LogLevel.DEBUG,
            f"[SCORE] {scorer.__class__.__name__}: {new_score:.3f}",
        )
        return new_score, weight

    pairs = await asyncio.gather(*[async_score_noisy(scorer, weight) for scorer, weight in scorers])

    risk_score = 0 if is_trustworthy else int(min(100, sum(s * w for s, w in pairs)))

    Globals.LOGGER.log_all(
        "worker/score",
        LogLevel.DEBUG,
        f"[FINAL SCORE] {risk_score} for {domain} " + "(Trustworthy)" if is_trustworthy else "",
    )

    result = ScoreResult(risk_score=risk_score, component_scores=component_scores, order_id=order_id)
    return result
