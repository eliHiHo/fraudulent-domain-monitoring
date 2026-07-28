import asyncio
from worker.logic.score.virustotal_score import VirusTotalScore
from worker.logic.score.scorerBase import ScrapeResult, List

TEST_DOMAINS = [
    "clean.example.com",
    "ambiguous.example.com",
    "malicious.example.com",
    "completely_malicious.example.com",
]

MOCK_DOMAIN_STATS = {
    TEST_DOMAINS[0]: {"malicious": 0,  "suspicious": 0,  "harmless": 100},
    TEST_DOMAINS[1]: {"malicious": 3, "suspicious": 2, "harmless": 95},
    TEST_DOMAINS[2]: {"malicious": 90, "suspicious": 5,  "harmless": 5},
    TEST_DOMAINS[3]: {"malicious": 100, "suspicious": 0,  "harmless": 0},
}


async def score_url_monkey_patch(
        self,
        domain: str,
        scrape: ScrapeResult,
        scripts: List[str] = None,
) -> float:

    if domain in MOCK_DOMAIN_STATS:
        score = self._compute_score(MOCK_DOMAIN_STATS[domain])
        return score
    return 0


async def test_vt() -> None:
    VirusTotalScore.score_url = score_url_monkey_patch
    scorer = VirusTotalScore()

    #test low:
    result = await scorer.score_url(TEST_DOMAINS[0], None, [])
    assert(result == 0)

    #test medium:
    result = await scorer.score_url(TEST_DOMAINS[1], None, [])
    assert(0.35 < result <= 0.55)

    #test high:
    result = await scorer.score_url(TEST_DOMAINS[2], None, [])
    assert(0.55 < result)

    # test fully malicious:
    result = await scorer.score_url(TEST_DOMAINS[3], None, [])
    assert (result == 1)
