import pytest

from worker.logic.score.jsEntropy_score import JSEntropyScore
from worker.logic import globals as worker_globals


# ------------------------------------------------------------
# Fake Logger
# ------------------------------------------------------------
class DummyLogger:
    def log_all(self, *args, **kwargs):
        pass


@pytest.fixture(autouse=True)
def patch_logger(monkeypatch):
    """
    Replace real logger to avoid side effects in tests.
    """
    monkeypatch.setattr(worker_globals.Globals, "LOGGER", DummyLogger())


@pytest.fixture
def scorer():
    return JSEntropyScore()


# ------------------------------------------------------------
# Helper JS samples
# ------------------------------------------------------------
NORMAL_JS = """
function calculateTotal(price, taxRate) {
    const subtotal = price * (1 + taxRate);
    const discount = subtotal > 100 ? subtotal * 0.1 : 0;
    const total = subtotal - discount;

    return Math.round(total * 100) / 100;
}
"""

MINIFIED_JS = "function a(b,c){return b+c}function d(e){return e.trim().toUpperCase()}"

OBFUSCATED_JS = """
var _0x12ab=['log','parse','random','value','charCodeAt'];
(function(_0x1a,_0x2b){
    while(true){
        try{
            var _0x3c=parseInt(_0x1a(0))/2;
            break;
        }catch(e){}
    }
})();

function x(){return Math['random']()*_0x12ab[2];}
"""

VERY_RANDOM_JS = "kiotervztbfgie2q70z&$§543$§vg8)%&/(398zufeahgfzduihud"


# ------------------------------------------------------------
# Basic scoring behavior
# ------------------------------------------------------------

@pytest.mark.asyncio
async def test_normal_js_has_low_score(scorer):
    score = await scorer.score_url("url", None, [NORMAL_JS])

    assert 0.1 <= score <= 0.55


@pytest.mark.asyncio
async def test_minified_js_has_medium_score(scorer):
    score = await scorer.score_url("url", None, [MINIFIED_JS])

    assert 0.45 <= score <= 0.75


@pytest.mark.asyncio
async def test_obfuscated_js_has_higher_score_than_normal(scorer):
    normal = await scorer.score_url("url", None, [NORMAL_JS])
    obf = await scorer.score_url("url", None, [OBFUSCATED_JS])

    assert obf > normal


@pytest.mark.asyncio
async def test_random_js_has_high_score(scorer):
    score = await scorer.score_url("url", None, [VERY_RANDOM_JS])

    assert 0.5 <= score <= 1.0


# ------------------------------------------------------------
# Edge cases
# ------------------------------------------------------------

@pytest.mark.asyncio
async def test_empty_scripts_returns_zero(scorer):
    score = await scorer.score_url("url", None, [])
    assert score == 0.0


@pytest.mark.asyncio
async def test_none_and_short_scripts_are_filtered(scorer):
    score = await scorer.score_url("url", None, ["", "short", None])
    assert score == 0.0


@pytest.mark.asyncio
async def test_whitespace_only_returns_zero(scorer):
    score = await scorer.score_url("url", None, ["   \n\t   "])
    assert score == 0.0


# ------------------------------------------------------------
# Internal method tests
# ------------------------------------------------------------

def test_clean_removes_whitespace(scorer):
    assert scorer._clean(" a b c \n\t ") == "abc"


def test_clean_handles_null_bytes(scorer):
    assert scorer._clean("a\x00b\x00c") == "abc"


def test_extract_js_filters_short_scripts(scorer):
    scripts = ["ok_script_is_long_enough____________________", "short", ""]
    result = scorer._extract_js(scripts)

    assert "short" not in result
    assert "ok_script" in result


def test_normalize_entropy_bounds(scorer):
    assert scorer._normalize_entropy(-5) == 0.0
    assert scorer._normalize_entropy(999) <= 1.0


def test_chunk_entropy_returns_value(scorer):
    text = "a" * 100 + "b" * 100 + "c" * 100
    entropy = scorer._chunk_entropy(text)

    assert isinstance(entropy, float)
    assert entropy >= 0.0


# ------------------------------------------------------------
# Ranking consistency
# ------------------------------------------------------------

@pytest.mark.asyncio
async def test_entropy_ranking_order(scorer):
    normal = await scorer.score_url("url", None, [NORMAL_JS])
    obf = await scorer.score_url("url", None, [OBFUSCATED_JS])
    random = await scorer.score_url("url", None, [VERY_RANDOM_JS])

    assert normal < obf < random


# ------------------------------------------------------------
# Determinism check
# ------------------------------------------------------------

@pytest.mark.asyncio
async def test_score_is_deterministic(scorer):
    score1 = await scorer.score_url("url", None, [MINIFIED_JS])
    score2 = await scorer.score_url("url", None, [MINIFIED_JS])

    assert score1 == score2