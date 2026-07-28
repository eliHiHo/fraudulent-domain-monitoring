import pytest
from contextlib import ExitStack
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from worker.logic.score.score_handler import create_score
from worker.logic.config import Config
from shared.persistence.objects import ScrapeResult

_FAKE_TRUSTWORTHY_DOMAINS = SimpleNamespace(domains_list=["google.com", "paypal.com", "amazon.com"])

_DB_ORDER_PATH = "worker.logic.score.score_handler.Globals.DB.get_order"
_TRUSTED_PATH  = "worker.logic.score.score_handler.Globals.TRUSTWORTHY_DOMAINS"
_VT_PATH  = "worker.logic.score.score_handler.VirusTotalScore.score_url"
_DS_PATH  = "worker.logic.score.score_handler.DomainScore.score_url"
_JS_PATH  = "worker.logic.score.score_handler.JSEntropyScore.score_url"
_WSS_PATH = "worker.logic.score.score_handler.WebsiteSimilarityScore.score_url"


def _make_scrape(order_id=1):
    s = ScrapeResult.__new__(ScrapeResult)
    s.order_id = order_id
    s.url = "https://example.com"
    s.html_blob = b""
    s.is_trustworthy = False
    s.timestamp = 0
    s.id = None
    return s


def _weighted_sum(vt, ds, js, wss):
    """Expected risk_score from the production formula: int(min(100, sum(s*w)))."""
    raw = (
        vt * Config.WEIGHT_VIRUSTOTAL +
        ds * Config.WEIGHT_DOMAIN_SCORE +
        js * Config.WEIGHT_JSENTROPY +
        wss * Config.WEIGHT_WEBSITE_SIMILARITY
    )
    return int(min(100, raw))


@pytest.mark.unit
async def test_weighted_sum_correctness():
    """risk_score is int(min(100, sum(scorer_output * weight))), not a weighted average."""
    vt, ds, js, wss = 0.0, 1.0, 0.0, 0.0
    expected = _weighted_sum(vt, ds, js, wss)

    with ExitStack() as stack:
        stack.enter_context(patch(_DB_ORDER_PATH, return_value=SimpleNamespace(is_trustworthy=False)))
        stack.enter_context(patch(_TRUSTED_PATH, _FAKE_TRUSTWORTHY_DOMAINS))
        stack.enter_context(patch(_VT_PATH,  new=AsyncMock(return_value=vt)))
        stack.enter_context(patch(_DS_PATH,  new=AsyncMock(return_value=ds)))
        stack.enter_context(patch(_JS_PATH,  new=AsyncMock(return_value=js)))
        stack.enter_context(patch(_WSS_PATH, new=AsyncMock(return_value=wss)))
        result = await create_score("https://example.com", _make_scrape(), [], "1")

    assert result.risk_score == expected


@pytest.mark.unit
async def test_equal_scores_scale_with_total_weight():
    """When all scorers return the same value, result equals that value * sum(weights), capped at 100."""
    uniform = 0.6
    total_weight = (
        Config.WEIGHT_VIRUSTOTAL + Config.WEIGHT_DOMAIN_SCORE +
        Config.WEIGHT_JSENTROPY + Config.WEIGHT_WEBSITE_SIMILARITY
    )
    expected = int(min(100, uniform * total_weight))

    with ExitStack() as stack:
        stack.enter_context(patch(_DB_ORDER_PATH, return_value=SimpleNamespace(is_trustworthy=False)))
        stack.enter_context(patch(_TRUSTED_PATH, _FAKE_TRUSTWORTHY_DOMAINS))
        stack.enter_context(patch(_VT_PATH,  new=AsyncMock(return_value=uniform)))
        stack.enter_context(patch(_DS_PATH,  new=AsyncMock(return_value=uniform)))
        stack.enter_context(patch(_JS_PATH,  new=AsyncMock(return_value=uniform)))
        stack.enter_context(patch(_WSS_PATH, new=AsyncMock(return_value=uniform)))
        result = await create_score("https://example.com", _make_scrape(), [], "1")

    assert result.risk_score == expected


@pytest.mark.unit
def test_all_scorer_weights_are_positive():
    assert Config.WEIGHT_VIRUSTOTAL > 0
    assert Config.WEIGHT_DOMAIN_SCORE > 0
    assert Config.WEIGHT_JSENTROPY > 0
    assert Config.WEIGHT_WEBSITE_SIMILARITY > 0


@pytest.mark.unit
async def test_scorer_failure_uses_output_scorer_error():
    """A failing scorer falls back to Config.OUTPUT_SCORER_ERROR and contributes to the weighted sum."""
    with ExitStack() as stack:
        stack.enter_context(patch(_DB_ORDER_PATH, return_value=SimpleNamespace(is_trustworthy=False)))
        stack.enter_context(patch(_TRUSTED_PATH, _FAKE_TRUSTWORTHY_DOMAINS))
        stack.enter_context(patch(_VT_PATH,  new=AsyncMock(side_effect=Exception("API down"))))
        stack.enter_context(patch(_DS_PATH,  new=AsyncMock(return_value=0.0)))
        stack.enter_context(patch(_JS_PATH,  new=AsyncMock(return_value=0.0)))
        stack.enter_context(patch(_WSS_PATH, new=AsyncMock(return_value=0.0)))
        result = await create_score("https://example.com", _make_scrape(), [], "1")

    expected = _weighted_sum(Config.OUTPUT_SCORER_ERROR, 0.0, 0.0, 0.0)
    assert result.risk_score == expected


@pytest.mark.unit
async def test_component_scores_stored_individually():
    """ScoreResult must contain one ComponentResult per scorer."""
    with ExitStack() as stack:
        stack.enter_context(patch(_DB_ORDER_PATH, return_value=SimpleNamespace(is_trustworthy=False)))
        stack.enter_context(patch(_TRUSTED_PATH, _FAKE_TRUSTWORTHY_DOMAINS))
        stack.enter_context(patch(_VT_PATH,  new=AsyncMock(return_value=0.1)))
        stack.enter_context(patch(_DS_PATH,  new=AsyncMock(return_value=0.8)))
        stack.enter_context(patch(_JS_PATH,  new=AsyncMock(return_value=0.3)))
        stack.enter_context(patch(_WSS_PATH, new=AsyncMock(return_value=0.2)))
        result = await create_score("https://example.com", _make_scrape(), [], "1")

    assert len(result.component_scores) == 4
    names = {cs.scorer_name for cs in result.component_scores}
    assert names == {"VirusTotalScore", "DomainScore", "JSEntropyScore", "WebsiteSimilarityScore"}


@pytest.mark.unit
async def test_trustworthy_order_yields_zero_score():
    """is_trustworthy=True must force risk_score to 0 regardless of scorer outputs."""
    with ExitStack() as stack:
        stack.enter_context(patch(_DB_ORDER_PATH, return_value=SimpleNamespace(is_trustworthy=True)))
        stack.enter_context(patch(_TRUSTED_PATH, _FAKE_TRUSTWORTHY_DOMAINS))
        stack.enter_context(patch(_VT_PATH,  new=AsyncMock(return_value=1.0)))
        stack.enter_context(patch(_DS_PATH,  new=AsyncMock(return_value=1.0)))
        stack.enter_context(patch(_JS_PATH,  new=AsyncMock(return_value=1.0)))
        stack.enter_context(patch(_WSS_PATH, new=AsyncMock(return_value=1.0)))
        result = await create_score("https://example.com", _make_scrape(), [], "1")

    assert result.risk_score == 0
