import pytest
from worker.logic.score.domain_score import (
    DomainScore,
    ParsedDomain,
    _ocr_normalize,
    _ocr_similarity,
    parse_domain,
)


# Bucket thresholds: low <= 0.10 < medium <= 0.25 < high
def _classify(score: float) -> str:
    if score <= 0.10:
        return "low"
    if score <= 0.25:
        return "medium"
    return "high"


# Test cases — copied verbatim from the smoke-test audit so every branch
# reference (B*, Y*, S*, R*, Fix*) is preserved as a readable test id.

# --- Benign / false-positive checks ----------------------------------------
BENIGN = [
    ("google.com", "low", "exact trusted domain (B3 self-match excluded)"),
    ("paypal.com", "low", "exact trusted domain"),
    ("amazon.com", "low", "exact trusted domain"),
    ("microsoft.com", "low", "exact trusted domain"),
    ("apple.com", "low", "exact trusted domain"),
    ("facebook.com", "low", "exact trusted domain (new fixture)"),
    ("linkedin.com", "low", "exact trusted domain (new fixture)"),
    ("walmart.com", "low", "exact trusted domain (new fixture)"),
    ("example.com", "low", "generic benign, no scorer fires"),
    ("wikipedia.org", "low", "benign, no signals"),
    ("stackoverflow.com", "low", "long benign word, no structural abuse"),
    ("amazonian.com", "low", "FP guard B5e: 'amazon' prefix, overhang 3 < 5"),
    ("bestapple.com", "low", "FP guard B5e: 'apple' suffix, overhang 4 < 5"),
    (
        "amazonabcd.com",
        "low",
        "FP guard B5e boundary: overhang exactly 4, below threshold",
    ),
]

# --- Brand abuse — token, affix, and keyword interactions ------------------
BRAND_ABUSE = [
    ("paypal-login.com", "high", "B4a token match + login keyword"),
    ("apple-support.com", "high", "B4a token match + support keyword"),
    ("microsoft-verify-now.net", "high", "B4a token match + verify keyword"),
    (
        "paypal-secure-account.xyz",
        "high",
        "B4a token + 2 suspicious keywords + untrusted TLD",
    ),
    (
        "applestore-login.com",
        "high",
        "B4b startswith 'apple', 'login' separate keyword token",
    ),
    (
        "microsofthelp-secure.com",
        "high",
        "B4b startswith 'microsoft', 'secure' separate keyword",
    ),
    (
        "paypaldirect-verify.net",
        "high",
        "B4b startswith 'paypal', 'verify' separate keyword",
    ),
    (
        "login-storeapple.com",
        "high",
        "B4c 'login' keyword + endswith 'apple' (storeapple token)",
    ),
    ("verify-amazingamazon.com", "high", "B4c 'verify' + endswith 'amazon'"),
    ("secure-globalpaypal.com", "high", "B4c 'secure' + endswith 'paypal'"),
    ("paypallogin.com", "high", "glued: 'paypal'+'login' without separator -> 0.85"),
    ("paypal-anmelden.de", "high", "B4a token match + German keyword 'anmelden'"),
    (
        "amazon-shopping-deals.net",
        "high",
        "B2 token match, no keyword (still 0.80 tier)",
    ),
    ("amazonshopping.net", "medium", "B5c startswith 'amazon', overhang 8, no keyword"),
    ("googleanalytics-tools.com", "high", "B5c startswith 'google' with long overhang"),
    ("amazonabcde.com", "medium", "B5c overhang exactly 5 - at threshold"),
    ("amazonabcdef.com", "medium", "B5c overhang 6"),
    ("onlineshopamazon.com", "medium", "B5d endswith 'amazon', overhang 10"),
    ("mystorepaypal.net", "medium", "B5d endswith 'paypal', overhang 7"),
    ("iloveapple.com", "medium", "B5d endswith 'apple', overhang 5 at threshold"),
]

# --- TLD-relative brand scoring --------------------------------------------
TLD_CASES = [
    ("paypal.xyz", "high", "B6a: exact trusted brand on untrusted TLD"),
    ("google.tk", "high", "B6a: exact brand on ccTLD not in trusted set"),
    ("microsoft.co", "high", "B6a: exact brand on non-canonical ccTLD"),
    ("facebook.xyz", "high", "B6a: facebook on untrusted TLD (new fixture)"),
    ("paypai.xyz", "high", "B6b: typo-near-paypal + untrusted TLD stacks with Y5a"),
    ("facebookxy.xyz", "high", "B6b + Y5b: d=2 from facebook + untrusted TLD"),
    ("paypal.co.uk", "high", "B6a: paypal on .co.uk (not in trusted set for paypal)"),
    ("paypal.com.au", "high", "B6a: paypal on .com.au"),
    ("paypal-login.co.uk", "high", "Full stack: B4a on multi-level TLD .co.uk"),
]

# --- Typosquatting — edit distance -----------------------------------------
TYPO_EDIT_DISTANCE = [
    ("paypai.com", "high", "Y5a: d=1 l->i"),
    ("amazom.com", "high", "Y5a: d=1 n->m"),
    ("googlr.com", "high", "Y5a: d=1 e->r"),
    ("microsft.com", "high", "Y5a: d=1 deletion"),
    ("applle.com", "high", "Y5a: d=1 double-l insertion"),
    ("amazn.com", "high", "Y5a: d=1 deletion"),
    ("gooogle.com", "high", "Y5a: d=1 insertion"),
    (
        "microzoff.com",
        "high",
        "Y5b: d=2 on microsoft (len 9 >= 6) -> OCR confusable scorer fires at 0.80",
    ),
    ("apppel.com", "medium", "Y5c: phonetic scorer fires for apppel~apple -> medium"),
    (
        "ammazzon.com",
        "medium",
        "Y5c: d=2 now qualifies (amazon len 6 >= 6) + phonetic -> medium",
    ),
]

# --- Typosquatting — transposition -----------------------------------------
TYPO_TRANSPOSITION = [
    ("googel.com", "high", "Y6a: adjacent transposition le->el"),
    ("appel.com", "high", "Y6a: adjacent swap (apple -> appel)"),
    (
        "gelogo.com",
        "low",
        "Y6b: scrambled 'google' - more than 2 diffs, transposition rejects",
    ),
    ("olpacy.com", "low", "Y6b: scrambled 'apple' - no scorer matches"),
]

# --- Typosquatting — OCR engine signal (Tesseract-agnostic) ----------------
TYPO_OCR_ENGINE = [
    (
        "paypa1.com",
        "high",
        "OCR_ENGINE: '1' renders as 'l' -> reads 'paypal' (fallback: Y7a)",
    ),
    (
        "g00gle.com",
        "high",
        "OCR_ENGINE: '0' renders as 'o' -> reads 'google' (fallback: Y7a)",
    ),
    (
        "rnicrosoft.com",
        "high",
        "OCR_ENGINE: 'rn' may read as 'm' -> reads 'microsoft' (fallback: Y8a)",
    ),
    ("paypal.com", "low", "OCR_ENGINE guard: exact trusted domain excluded"),
    ("google.com", "low", "OCR_ENGINE guard: exact trusted domain excluded (google)"),
    ("microsoft.com", "low", "OCR_ENGINE guard: exact trusted domain excluded (msft)"),
    ("example.com", "low", "OCR_ENGINE guard: unrelated domain, no signal"),
    ("wikipedia.org", "low", "OCR_ENGINE guard: unrelated domain, no signal (wp)"),
]

# --- Typosquatting — confusables -------------------------------------------
TYPO_CONFUSABLES = [
    ("paypa1.com", "high", "Y7a: 1->l exact match to paypal"),
    ("g00gle.com", "high", "Y7a: 00->oo exact match to google"),
    ("app1e.com", "high", "Y7a: 1->l exact match to apple"),
    ("paypa1i.com", "high", "Y7b: 1->l normalization then d=1 remaining edit"),
    ("g00gie.com", "high", "Y7b: 00->oo then d=1 (l->i)"),
    ("arnazon.com", "high", "Y8a: rn -> m exact match to amazon"),
    ("vvalmart.com", "high", "Y8a: vv -> w exact match to walmart"),
]

# --- Typosquatting — Unicode homoglyphs, punycode, mixed script ------------
TYPO_UNICODE = [
    ("раypal.com", "high", "Y9b/Y10/Y11: Cyrillic р,а lookalikes of paypal"),
    ("аpple.com", "high", "Y9b/Y10/Y11: leading Cyrillic а -> apple"),
    ("рaypal.com", "high", "Y11: single Cyrillic char in otherwise-Latin label"),
    (
        "xn--pple-43d.com",
        "high",
        "Punycode SLD (apple with Cyrillic а) - Y10 similarity path",
    ),
    (
        "xn--80ak6aa92e.com",
        "high",
        "Punycode SLD (fully-Cyrillic apple lookalike) - Y10 signal",
    ),
    (
        "XN--PPLE-43D.COM",
        "high",
        "Uppercase punycode still lowercased by parser, decode works",
    ),
    ("xn--.com", "low", "Malformed punycode: decode raises, caught, no crash"),
    (
        "xn--notvalid.com",
        "low",
        "Invalid ACE sequence: decode fails, no crash, no score",
    ),
]

# --- Typosquatting — similarity fallback (Y12) -----------------------------
TYPO_SIMILARITY_FALLBACK = [
    ("amaz.com", "low", "Y12a: candidate len 4 < 8, fallback guard blocks"),
    (
        "facebooksss.com",
        "low",
        "Y12c: len diff 11 vs 8 = 3 > 2, guard blocks; no other scorer fires",
    ),
    ("zzzebook.com", "low", "Y12d: first char mismatch; also no other scorer fires"),
    ("facebooks.com", "high", "Y5a wins over Y12e: d=1 from facebook, Y5a=0.90"),
]

# --- Subdomain abuse (B7) --------------------------------------------------
SUBDOMAIN_ABUSE = [
    ("google.com.evil.xyz", "high", "B7c: 'google' token in subdomain 'google.com'"),
    (
        "paypal.login.secure-site.xyz",
        "high",
        "B7d: 'paypal' + 'login'/'secure' keywords",
    ),
    (
        "amazon-support.account-verify.ru",
        "high",
        "B7d: 'amazon' + 'support'/'account'/'verify' keywords",
    ),
    (
        "login.microsoft.com.attacker.biz",
        "high",
        "B7d: brand sandwiched in deep subdomain + 'login' keyword",
    ),
    (
        "docs.google.com",
        "low",
        "B7b guard: 'google' is registrable, skip subdomain scorer",
    ),
    ("mail.google.com", "low", "B7b guard"),
    ("login.paypal.com", "low", "B7b guard: even 'login' subdomain of trusted is safe"),
    ("accounts.google.com", "low", "B7b guard: trusted registrable"),
    ("some-tool.github.io", "low", "Unrelated subdomain on PSL private suffix"),
    (
        "myamazongarden.hostedon.xyz",
        "low",
        "B7g: 'amazon' is substring inside a single token 'myamazongarden'",
    ),
    (
        "notamazon.attacker.biz",
        "low",
        "B7g: 'amazon' substring - must NOT count as token match",
    ),
    (
        "paypalclone.someservice.com",
        "low",
        "B7g: 'paypal' substring in subdomain, not a clean token",
    ),
    (
        "xn--pple-43d.attacker.xyz",
        "high",
        "ICU skeleton normalizes decoded homograph subdomain to trusted brand",
    ),
]

# --- Structure signals ------------------------------------------------------
STRUCTURE = [
    (
        "thirteencharbc.com",
        "low",
        "S1c: len 14 (medium tier 0.25) -> 0.037 final, below medium bucket",
    ),
    (
        "abcdefghijklmnopqrs.com",
        "medium",
        "S1b: len 19 (high tier 0.50) -> reaches medium bucket",
    ),
    ("abcdefghijklmnopqrstuvwxy.com", "medium", "S1a: len 25 (very high tier 0.75)"),
    ("abc-def.com", "low", "S2c: 2 hyphens only, medium struct tier, low bucket"),
    ("a-b-c-d.com", "low", "S2b: 3 hyphens (+ 4 tokens boost), still low bucket"),
    ("a-b-c-d-e.com", "medium", "S2a+S5a: 4 hyphens + 5 tokens -> medium bucket"),
    ("a1a2a3b.com", "low", "S3c: 3 digits (medium tier 0.20), low bucket"),
    ("a1a2a3a4.com", "low", "S3b: 4 digits (high tier 0.45), low bucket"),
    (
        "a1a2a3a4a5a6.com",
        "medium",
        "S3a: 6 digits (very high tier 0.70), medium bucket",
    ),
    (
        "a1b2c3d4.com",
        "low",
        "S4b: switches fire structure only; unique-ratio gate raised to 12 chars, no randomness stack",
    ),
    ("aaabcdefg.com", "low", "S6c: 3-run only (medium tier 0.20), low bucket"),
    ("aaaabcdefg.com", "low", "S6b: 4-run only (high tier 0.45), low bucket"),
    (
        "aaaaabcdefg.com",
        "low",
        "S6a: repeated-char-run scorer not implemented; no structure signal fires",
    ),
    (
        "super-secure-bank-login-now.xyz",
        "medium",
        "Stacked: length + hyphens + tokens (3 signals, +0.12 boost)",
    ),
    (
        "secure-verify-account-login-now-online.xyz",
        "medium",
        "Stacked max tier across length/hyphens/tokens",
    ),
    ("update-1-2-3-verify.net", "medium", "Stacked: tokens + digits + hyphens"),
    ("12345678-shop.com", "medium", "Digit-heavy + hyphen"),
    ("abcdef123456xyz.io", "medium", "Alphanum mix + digits + length"),
]

# --- Randomness / keysmash -------------------------------------------------
RANDOMNESS = [
    (
        "prqsxabc.com",
        "low",
        "R2b: run=5 fires consonant MEDIUM (0.25) + vowel MEDIUM (0.25); combined 0.35*0.15=0.052",
    ),
    (
        "prqsxyabc.com",
        "low",
        "R2a: 'y' treated as vowel breaks run to 5; consonant MEDIUM only; 0.25*0.15=0.037",
    ),
    (
        "xqabcdef.com",
        "low",
        "R4c: bigram scorer not implemented; 2 vowels -> no vowel-ratio score fires; 0.0",
    ),
    (
        "xqjqabcd.com",
        "low",
        "R4b: bigram scorer not implemented; vowel MEDIUM only (0.25*0.15=0.037)",
    ),
    (
        "abcdefghij.com",
        "low",
        "R3b: ratio == 1.0 (very high tier) but alone = 0.098, low bucket",
    ),
    (
        "xkqjzvbm.io",
        "medium",
        "R1b: 0 vowels + long consonant run + unusual bigrams (3 signals, boost)",
    ),
    ("qwrtpsdkz.io", "medium", "R1b: 0 vowels + very long consonant run"),
    ("nqxzjqkbv.net", "medium", "R4a: 3+ unusual bigrams stacked"),
    ("bxjvwqxzk.com", "medium", "R4a: many unusual bigrams"),
]

# --- Normalization and edge cases ------------------------------------------
NORMALIZATION = [
    ("paypal.com", "low", "Trusted domain"),
    ("PAYPAL.COM", "low", "All-uppercase domain, lowercased by parser"),
    ("Paypal.Com", "low", "Mixed case domain"),
    ("paypal.com", "low", "Domain without port"),
    ("paypal.com", "low", "Trailing dot stripped by parser"),
    ("paypal.com", "low", "Domain input"),
    ("   paypal.com   ", "low", "Whitespace-padded input trimmed"),
    ("XN--PPLE-43D.COM", "high", "Uppercase punycode still detected after lowercasing"),
    (
        "paypal_login.com",
        "high",
        "Underscore works as token separator (tokenize regex [-_]+)",
    ),
    ("example.co.uk", "low", "P9: multi-level TLD parsed by PSL"),
    ("bbc.co.uk", "low", "P9: benign multi-level TLD"),
    ("some.service.github.io", "low", "P10: PSL private suffix 'github.io'"),
]

# --- Malformed / pathological input ----------------------------------------
MALFORMED_INPUT = [
    ("", "low", "Empty string -> parse_domain returns None"),
    ("   ", "low", "Pure whitespace -> None"),
    (
        "not a url at all",
        "low",
        "Garbage with space: after http:// prefix, hostname='not', scored 0",
    ),
    ("http://", "low", "Scheme only, no hostname"),
    ("://nohost", "low", "Bare scheme marker, urlparse returns empty host"),
    ("http://[malformed", "low", "Malformed URL does not crash parser"),
    ("a.com", "low", "Very short label, below every scorer's length guard"),
]

# --- IPv4 ------------------------------------------------------------------
IPV4 = [
    ("1.2.3.4", "high", "IPv4 short-circuit returns 0.70 (raw IP is phishing signal)"),
    ("8.8.8.8", "high", "IPv4 canonical"),
    ("0.0.0.0", "high", "IPv4 edge canonical"),
    ("255.255.255.255", "high", "IPv4 edge canonical"),
    (
        "999.999.999.999",
        "low",
        "Invalid IPv4: not matched by IPv4Address, falls through to tldextract",
    ),
]

# --- Fix regression tests --------------------------------------------------
FIX_REGRESSIONS = [
    (
        "pаypal.com",
        "high",
        "Fix1: Cyrillic а in paypal -> homograph short-circuit 0.95",
    ),
    (
        "reddit.com",
        "low",
        "Fix2: benign domain, no brand signals -> FP guard",
    ),
    (
        "evil.com",
        "low",
        "Fix2: generic domain, no suspicious brand tokens -> FP guard",
    ),
    (
        "example.com",
        "low",
        "Fix3: generic domain -> FP guard",
    ),
    ("paypa‍l.com", "high", "Fix3: ZWJ in hostname -> 0.80 invisible score"),
    ("paypal-de.com", "high", "Fix4: brand + DE country code -> 0.33 final"),
    (
        "paypal.xn--p1ai",
        "high",
        "Fix5: trusted brand on punycode TLD -> short-circuit",
    ),
]

# ---------------------------------------------------------------------------
# Parametrized integration tests — one function per category
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("url, expected_bucket, note", BENIGN, ids=[n for _, _, n in BENIGN])
async def test_benign_domains_score_low(scorer, url, expected_bucket, note):
    score = await scorer.score_url(url, None, [])
    assert 0.0 <= score <= 1.0, f"Score out of range for {url!r}"
    actual = _classify(score)
    assert actual == expected_bucket, (
        f"Bucket mismatch for {url!r}: expected {expected_bucket}, "
        f"got {actual} (score={score:.3f}). Note: {note}"
    )


@pytest.mark.parametrize(
    "url, expected_bucket, note", BRAND_ABUSE, ids=[n for _, _, n in BRAND_ABUSE]
)
async def test_brand_abuse_scoring(scorer, url, expected_bucket, note):
    score = await scorer.score_url(url, None, [])
    assert 0.0 <= score <= 1.0, f"Score out of range for {url!r}"
    actual = _classify(score)
    assert actual == expected_bucket, (
        f"Bucket mismatch for {url!r}: expected {expected_bucket}, "
        f"got {actual} (score={score:.3f}). Note: {note}"
    )


@pytest.mark.parametrize(
    "url, expected_bucket, note", TLD_CASES, ids=[n for _, _, n in TLD_CASES]
)
async def test_tld_relative_brand_scoring(scorer, url, expected_bucket, note):
    score = await scorer.score_url(url, None, [])
    assert 0.0 <= score <= 1.0, f"Score out of range for {url!r}"
    actual = _classify(score)
    assert actual == expected_bucket, (
        f"Bucket mismatch for {url!r}: expected {expected_bucket}, "
        f"got {actual} (score={score:.3f}). Note: {note}"
    )


@pytest.mark.parametrize(
    "url, expected_bucket, note",
    TYPO_EDIT_DISTANCE,
    ids=[n for _, _, n in TYPO_EDIT_DISTANCE],
)
async def test_typo_edit_distance(scorer, url, expected_bucket, note):
    score = await scorer.score_url(url, None, [])
    assert 0.0 <= score <= 1.0, f"Score out of range for {url!r}"
    actual = _classify(score)
    assert actual == expected_bucket, (
        f"Bucket mismatch for {url!r}: expected {expected_bucket}, "
        f"got {actual} (score={score:.3f}). Note: {note}"
    )


@pytest.mark.parametrize(
    "url, expected_bucket, note",
    TYPO_TRANSPOSITION,
    ids=[n for _, _, n in TYPO_TRANSPOSITION],
)
async def test_typo_transposition(scorer, url, expected_bucket, note):
    score = await scorer.score_url(url, None, [])
    assert 0.0 <= score <= 1.0, f"Score out of range for {url!r}"
    actual = _classify(score)
    assert actual == expected_bucket, (
        f"Bucket mismatch for {url!r}: expected {expected_bucket}, "
        f"got {actual} (score={score:.3f}). Note: {note}"
    )


@pytest.mark.parametrize(
    "url, expected_bucket, note",
    TYPO_OCR_ENGINE,
    ids=[n for _, _, n in TYPO_OCR_ENGINE],
)
async def test_typo_ocr_engine_or_fallback(scorer, url, expected_bucket, note):
    """ _score_typo_ocr_engine returns 0.0 when Tesseract is not installed
    """
    score = await scorer.score_url(url, None, [])
    assert 0.0 <= score <= 1.0, f"Score out of range for {url!r}"
    actual = _classify(score)
    assert actual == expected_bucket, (
        f"Bucket mismatch for {url!r}: expected {expected_bucket}, "
        f"got {actual} (score={score:.3f}). Note: {note}"
    )


@pytest.mark.parametrize(
    "url, expected_bucket, note",
    TYPO_CONFUSABLES,
    ids=[n for _, _, n in TYPO_CONFUSABLES],
)
async def test_typo_confusables(scorer, url, expected_bucket, note):
    score = await scorer.score_url(url, None, [])
    assert 0.0 <= score <= 1.0, f"Score out of range for {url!r}"
    actual = _classify(score)
    assert actual == expected_bucket, (
        f"Bucket mismatch for {url!r}: expected {expected_bucket}, "
        f"got {actual} (score={score:.3f}). Note: {note}"
    )


@pytest.mark.parametrize(
    "url, expected_bucket, note",
    TYPO_UNICODE,
    ids=[n for _, _, n in TYPO_UNICODE],
)
async def test_typo_unicode_homoglyphs(scorer, url, expected_bucket, note):
    score = await scorer.score_url(url, None, [])
    assert 0.0 <= score <= 1.0, f"Score out of range for {url!r}"
    actual = _classify(score)
    assert actual == expected_bucket, (
        f"Bucket mismatch for {url!r}: expected {expected_bucket}, "
        f"got {actual} (score={score:.3f}). Note: {note}"
    )


@pytest.mark.parametrize(
    "url, expected_bucket, note",
    TYPO_SIMILARITY_FALLBACK,
    ids=[n for _, _, n in TYPO_SIMILARITY_FALLBACK],
)
async def test_typo_similarity_fallback(scorer, url, expected_bucket, note):
    score = await scorer.score_url(url, None, [])
    assert 0.0 <= score <= 1.0, f"Score out of range for {url!r}"
    actual = _classify(score)
    assert actual == expected_bucket, (
        f"Bucket mismatch for {url!r}: expected {expected_bucket}, "
        f"got {actual} (score={score:.3f}). Note: {note}"
    )


@pytest.mark.parametrize(
    "url, expected_bucket, note",
    SUBDOMAIN_ABUSE,
    ids=[n for _, _, n in SUBDOMAIN_ABUSE],
)
async def test_subdomain_abuse(scorer, url, expected_bucket, note):
    score = await scorer.score_url(url, None, [])
    assert 0.0 <= score <= 1.0, f"Score out of range for {url!r}"
    actual = _classify(score)
    assert actual == expected_bucket, (
        f"Bucket mismatch for {url!r}: expected {expected_bucket}, "
        f"got {actual} (score={score:.3f}). Note: {note}"
    )


@pytest.mark.parametrize(
    "url, expected_bucket, note", STRUCTURE, ids=[n for _, _, n in STRUCTURE]
)
async def test_structure_signals(scorer, url, expected_bucket, note):
    score = await scorer.score_url(url, None, [])
    assert 0.0 <= score <= 1.0, f"Score out of range for {url!r}"
    actual = _classify(score)
    assert actual == expected_bucket, (
        f"Bucket mismatch for {url!r}: expected {expected_bucket}, "
        f"got {actual} (score={score:.3f}). Note: {note}"
    )


@pytest.mark.parametrize(
    "url, expected_bucket, note", RANDOMNESS, ids=[n for _, _, n in RANDOMNESS]
)
async def test_randomness_signals(scorer, url, expected_bucket, note):
    score = await scorer.score_url(url, None, [])
    assert 0.0 <= score <= 1.0, f"Score out of range for {url!r}"
    actual = _classify(score)
    assert actual == expected_bucket, (
        f"Bucket mismatch for {url!r}: expected {expected_bucket}, "
        f"got {actual} (score={score:.3f}). Note: {note}"
    )


@pytest.mark.parametrize(
    "url, expected_bucket, note",
    NORMALIZATION,
    ids=[n for _, _, n in NORMALIZATION],
)
async def test_normalization_and_edge_cases(scorer, url, expected_bucket, note):
    score = await scorer.score_url(url, None, [])
    assert 0.0 <= score <= 1.0, f"Score out of range for {url!r}"
    actual = _classify(score)
    assert actual == expected_bucket, (
        f"Bucket mismatch for {url!r}: expected {expected_bucket}, "
        f"got {actual} (score={score:.3f}). Note: {note}"
    )


@pytest.mark.parametrize(
    "url, expected_bucket, note",
    MALFORMED_INPUT,
    ids=[n for _, _, n in MALFORMED_INPUT],
)
async def test_malformed_input_no_crash(scorer, url, expected_bucket, note):
    score = await scorer.score_url(url, None, [])
    assert 0.0 <= score <= 1.0, f"Score out of range for {url!r}"
    actual = _classify(score)
    assert actual == expected_bucket, (
        f"Bucket mismatch for {url!r}: expected {expected_bucket}, "
        f"got {actual} (score={score:.3f}). Note: {note}"
    )


@pytest.mark.parametrize(
    "url, expected_bucket, note", IPV4, ids=[n for _, _, n in IPV4]
)
async def test_ipv4_handling(scorer, url, expected_bucket, note):
    score = await scorer.score_url(url, None, [])
    assert 0.0 <= score <= 1.0, f"Score out of range for {url!r}"
    actual = _classify(score)
    assert actual == expected_bucket, (
        f"Bucket mismatch for {url!r}: expected {expected_bucket}, "
        f"got {actual} (score={score:.3f}). Note: {note}"
    )


@pytest.mark.parametrize(
    "url, expected_bucket, note",
    FIX_REGRESSIONS,
    ids=[n for _, _, n in FIX_REGRESSIONS],
)
async def test_fix_regressions(scorer, url, expected_bucket, note):
    score = await scorer.score_url(url, None, [])
    assert 0.0 <= score <= 1.0, f"Score out of range for {url!r}"
    actual = _classify(score)
    assert actual == expected_bucket, (
        f"Bucket mismatch for {url!r}: expected {expected_bucket}, "
        f"got {actual} (score={score:.3f}). Note: {note}"
    )


# Score-range sanity test "Score bleibt immer im Bereich 0–1"
# Every URL-case across all categories, checking only the range invariant.

_ALL_CASES_BY_CATEGORY = [
    ("BENIGN", BENIGN),
    ("BRAND_ABUSE", BRAND_ABUSE),
    ("TLD_CASES", TLD_CASES),
    ("TYPO_EDIT_DISTANCE", TYPO_EDIT_DISTANCE),
    ("TYPO_TRANSPOSITION", TYPO_TRANSPOSITION),
    ("TYPO_OCR_ENGINE", TYPO_OCR_ENGINE),
    ("TYPO_CONFUSABLES", TYPO_CONFUSABLES),
    ("TYPO_UNICODE", TYPO_UNICODE),
    ("TYPO_SIMILARITY_FALLBACK", TYPO_SIMILARITY_FALLBACK),
    ("SUBDOMAIN_ABUSE", SUBDOMAIN_ABUSE),
    ("STRUCTURE", STRUCTURE),
    ("RANDOMNESS", RANDOMNESS),
    ("NORMALIZATION", NORMALIZATION),
    ("MALFORMED_INPUT", MALFORMED_INPUT),
    ("IPV4", IPV4),
    ("FIX_REGRESSIONS", FIX_REGRESSIONS),
]

_ALL_RANGE_CASES = [
    (url, cat) for cat, cases in _ALL_CASES_BY_CATEGORY for url, _, _ in cases
]
_ALL_RANGE_IDS = [
    f"{cat}:{url or '<empty>'}"
    for cat, cases in _ALL_CASES_BY_CATEGORY
    for url, _, _ in cases
]


@pytest.mark.parametrize("url, cat", _ALL_RANGE_CASES, ids=_ALL_RANGE_IDS)
async def test_score_always_in_range(scorer, url, cat):
    score = await scorer.score_url(url, None, [])
    assert 0.0 <= score <= 1.0, (
        f"Score {score!r} out of [0, 1] for {url!r} (category: {cat})"
    )


# Pure helper unit tests


class TestPureHelpers:
    # --- parse_domain -------------------------------------------------------

    def test_parse_domain_empty_returns_none(self):
        assert parse_domain("") is None

    def test_parse_domain_whitespace_returns_none(self):
        assert parse_domain("   ") is None

    def test_parse_domain_schemeless_gets_prefix(self):
        result = parse_domain("google.com")
        assert result is not None
        assert result.domain == "google"
        assert result.suffix == "com"

    def test_parse_domain_ipv4_sets_is_ip(self):
        result = parse_domain("1.2.3.4")
        assert result is not None
        assert result.is_ip is True

    def test_parse_domain_trailing_dot_stripped(self):
        result = parse_domain("paypal.com.")
        assert result is not None
        assert result.domain == "paypal"

    def test_parse_domain_case_lowercased(self):
        result = parse_domain("GOOGLE.COM")
        assert result is not None
        assert result.domain == "google"
        assert result.suffix == "com"

    def test_parse_domain_port_stripped(self):
        result = parse_domain("paypal.com:8443")
        assert result is not None
        assert result.domain == "paypal"
        assert result.suffix == "com"

    def test_parse_domain_multi_level_tld(self):
        result = parse_domain("example.co.uk")
        assert result is not None
        assert result.domain == "example"
        assert result.suffix == "co.uk"

    def test_parse_domain_invalid_ipv4_falls_through(self):
        result = parse_domain("999.999.999.999")
        assert result is not None
        assert result.is_ip is False

    # --- ParsedDomain.registered_domain ------------------------------------

    def test_registered_domain_with_suffix(self):
        pd = ParsedDomain(
            host="paypal.com", subdomain="", domain="paypal", suffix="com", is_ip=False
        )
        assert pd.registered_domain == "paypal.com"

    def test_registered_domain_without_suffix(self):
        pd = ParsedDomain(
            host="paypal", subdomain="", domain="paypal", suffix="", is_ip=False
        )
        assert pd.registered_domain == "paypal"

    # --- _ocr_normalize ----------------------------------------------------

    def test_ocr_normalize_rn_to_m(self):
        assert _ocr_normalize("rn") == "m"

    def test_ocr_normalize_vv_to_w(self):
        assert _ocr_normalize("vv") == "w"

    def test_ocr_normalize_cl_to_d(self):
        assert _ocr_normalize("cl") == "d"

    def test_ocr_normalize_nn_to_m(self):
        assert _ocr_normalize("nn") == "m"

    def test_ocr_normalize_uppercase_lowercased_first(self):
        assert _ocr_normalize("RN") == "m"

    def test_ocr_normalize_word_with_confusable(self):
        assert _ocr_normalize("rnicrosoft") == "microsoft"

    # --- _ocr_similarity ---------------------------------------------------

    def test_ocr_similarity_identical_returns_one(self):
        assert _ocr_similarity("paypal", "paypal") == 1.0

    def test_ocr_similarity_first_empty_returns_zero(self):
        assert _ocr_similarity("", "abc") == 0.0

    def test_ocr_similarity_second_empty_returns_zero(self):
        assert _ocr_similarity("abc", "") == 0.0

    def test_ocr_similarity_result_in_range(self):
        val = _ocr_similarity("paypal", "paypa1")
        assert 0.0 <= val <= 1.0

    # --- DomainScore._tokenize_label ---------------------------------------

    def test_tokenize_hyphen_separator(self, scorer):
        assert scorer._tokenize_label("paypal-login") == ["paypal", "login"]

    def test_tokenize_underscore_separator(self, scorer):
        assert scorer._tokenize_label("paypal_login") == ["paypal", "login"]

    def test_tokenize_double_hyphen_collapsed(self, scorer):
        assert scorer._tokenize_label("paypal--login") == ["paypal", "login"]

    def test_tokenize_empty_string(self, scorer):
        assert scorer._tokenize_label("") == []

    # --- DomainScore._distance and _similarity_ratio -----------------------

    def test_distance_one_edit(self, scorer):
        assert scorer._distance("paypal", "paypa1") == 1

    def test_distance_identical(self, scorer):
        assert scorer._distance("paypal", "paypal") == 0

    def test_similarity_ratio_identical_returns_one(self, scorer):
        assert scorer._similarity_ratio("paypal", "paypal") == 1.0

    def test_similarity_ratio_first_empty_returns_zero(self, scorer):
        assert scorer._similarity_ratio("", "a") == 0.0

    def test_similarity_ratio_second_empty_returns_zero(self, scorer):
        assert scorer._similarity_ratio("a", "") == 0.0

    # --- DomainScore._shannon_entropy --------------------------------------

    def test_entropy_empty_string(self, scorer):
        assert scorer._shannon_entropy("") == 0.0

    def test_entropy_single_char(self, scorer):
        assert scorer._shannon_entropy("a") == 0.0

    def test_entropy_repeated_char(self, scorer):
        assert scorer._shannon_entropy("aa") == 0.0

    def test_entropy_two_distinct_chars(self, scorer):
        assert scorer._shannon_entropy("ab") == pytest.approx(1.0)

    # --- DomainScore._max_consonant_run ------------------------------------

    def test_max_consonant_run_empty(self, scorer):
        assert scorer._max_consonant_run("") == 0

    def test_max_consonant_run_all_vowels(self, scorer):
        assert scorer._max_consonant_run("aeiou") == 0

    def test_max_consonant_run_strength(self, scorer):
        # "str" run=3, then "e" breaks, then "ngth" run=4
        assert scorer._max_consonant_run("strength") == 4

    def test_max_consonant_run_all_consonants(self, scorer):
        assert scorer._max_consonant_run("xkqjzvbm") == 8

    # --- DomainScore._try_punycode_decode_label ----------------------------

    def test_punycode_decode_empty_returns_none(self, scorer):
        assert scorer._try_punycode_decode_label("") is None

    def test_punycode_decode_non_idn_returns_none(self, scorer):
        assert scorer._try_punycode_decode_label("google") is None

    def test_punycode_decode_valid_ace_returns_unicode(self, scorer):
        result = scorer._try_punycode_decode_label("xn--pple-43d")
        assert result is not None
        assert result != "xn--pple-43d"

    def test_punycode_decode_malformed_returns_none(self, scorer):
        # xn--notvalid has no valid ACE content; decode must not raise
        assert scorer._try_punycode_decode_label("xn--") is None

    # --- DomainScore._contains_non_ascii -----------------------------------

    def test_contains_non_ascii_pure_ascii(self, scorer):
        assert scorer._contains_non_ascii("paypal") is False

    def test_contains_non_ascii_cyrillic(self, scorer):
        # U+0430 CYRILLIC SMALL LETTER A
        assert scorer._contains_non_ascii("pаypal") is True
