
"""
Bewusst nicht angefasst:
- Keine Public-Suffix-Listen-Aktualisierung zur Laufzeit (tldextract-Snapshot)
- Keine IPv6-Unterstützung (nur IPv4)
"""

import unicodedata
from typing import List, Optional, Set

import icu

from shared.persistence.objects import ScrapeResult
from worker.logic.globals import Globals
from worker.logic.score.scorerBase import ScorerBase

from worker.logic.score.domain.domain_parsing import ParsedDomain, parse_domain
from worker.logic.score.domain.ocr import _ocr_normalize, _ocr_similarity
from worker.logic.score.domain.brand_scoring import _BrandAbuseMixin
from worker.logic.score.domain.typo_scoring import _TyposquattingMixin
from worker.logic.score.domain.structure_scoring import _StructureMixin
from worker.logic.score.domain.unicode_checks import _UnicodeMixin


class DomainScore(ScorerBase, _BrandAbuseMixin, _TyposquattingMixin, _StructureMixin, _UnicodeMixin):

    # --- Weights ---
    WEIGHT_BRAND_ABUSE = 0.35
    WEIGHT_TYPOSQUATTING = 0.35
    WEIGHT_STRUCTURE = 0.15
    WEIGHT_RANDOMNESS = 0.15

    # --- Brand ---
    MIN_BRAND_LABEL_LENGTH = 5
    SHORT_BRAND_LABELS = {"dhl", "ikea", "meta", "uber"}
    SCORE_BRAND_TOKEN_MATCH = 0.80
    SCORE_BRAND_TOKEN_MATCH_WITH_SUSPICIOUS_KEYWORD = 1.00
    SCORE_BRAND_PREFIX_SUFFIX_MATCH = 0.60
    SCORE_BRAND_PREFIX_SUFFIX_MATCH_WITH_SUSPICIOUS_KEYWORD = 0.85
    SCORE_BRAND_ON_UNTRUSTED_TLD = 0.80
    SCORE_BRAND_TYPO_ON_UNTRUSTED_TLD = 0.60
    SCORE_BRAND_SLD_TLD_COMPOSITION = 0.90
    SCORE_BRAND_PUNYCODE_TLD = 1.00
    SCORE_BRAND_IN_PATH = 0.60
    SCORE_SUBDOMAIN_TYPO = 0.80
    SCORE_INVISIBLE_UNICODE = 0.80
    INVISIBLE_UNICODE_CHARS = {"‍", "‮", "­"}
    SCORE_HOMOGRAPH_TRUSTED_BRAND = 0.95
    SCORE_BRAND_TOKEN_MATCH_WITH_COUNTRY_CODE = 0.95
    BRAND_COUNTRY_CODES: set[str] = {
        "de", "at", "ch", "uk", "fr", "it", "es", "eu", "nl", "pl", "us", "ca",
    }
    SCORE_BRAND_TLD_VISUAL_SIMILARITY = 0.75
    TLD_SIMILARITY: dict[str, set[str]] = {
        "com": {"co", "cm", "om"},
        "net": {"ne"},
        "org": {"og"},
    }

    # Subdomain-Abuse (Brand im Subdomain-Teil, während die registrierbare
    # Domain nicht zur Marke gehört – z. B. google.com.evil.xyz)
    SCORE_SUBDOMAIN_BRAND_ABUSE = 0.85
    SCORE_SUBDOMAIN_BRAND_ABUSE_WITH_SUSPICIOUS = 1.00

    SUSPICIOUS_BRAND_KEYWORDS = {
        "login", "signin", "secure", "verify", "verification",
        "account", "update", "support", "auth", "confirm",
        "password", "recovery",
        # German phishing terms
        "anmelden", "einloggen", "konto", "sicherheit", "passwort",
        "zahlung", "hilfe",
    }

    # --- Typosquatting ---
    MIN_TYPO_LABEL_LENGTH = 5
    MIN_LENGTH_FOR_DISTANCE_2_SCORE = 6
    HIGH_SIMILARITY_THRESHOLD = 0.90
    MEDIUM_SIMILARITY_THRESHOLD = 0.80

    # Performance: Labels mit stark abweichender Länge können per Edit-Distance
    # oder Confusable-Normalisierung ohnehin nicht matchen und werden übersprungen.
    MAX_TYPO_LENGTH_DIFF = 4

    # Conservative Similarity-Fallback: Mindestlänge und maximale Längendifferenz,
    # um false positives bei kurzen Labels zu vermeiden.
    MIN_LENGTH_FOR_SIMILARITY_FALLBACK = 8
    MAX_LENGTH_DIFF_FOR_SIMILARITY = 2

    SCORE_TYPO_DISTANCE_1 = 0.90
    SCORE_TYPO_DISTANCE_2 = 0.65
    SCORE_TYPO_TRANSPOSITION = 0.85
    SCORE_TYPO_CONFUSABLE_EXACT = 0.95
    SCORE_TYPO_CONFUSABLE_CLOSE = 0.80
    SCORE_TYPO_UNICODE_HOMOGRAPH = 1.00
    SCORE_TYPO_UNICODE_HOMOGRAPH_CLOSE = 0.85
    SCORE_TYPO_PUNYCODE_SIGNAL = 0.85
    SCORE_TYPO_NON_ASCII_SIGNAL = 0.80
    SCORE_TYPO_MIXED_SCRIPT = 0.95
    SCORE_TYPO_SIMILARITY_HIGH = 0.75
    SCORE_TYPO_PHONETIC = 0.70
    SCORE_TYPO_OCR_ENGINE_EXACT = 0.98
    SCORE_TYPO_OCR_ENGINE_CLOSE = 0.85
    # Die ehemalige MEDIUM-Stufe des Similarity-Fallbacks wurde entfernt.
    LENGTH_THRESHOLD_MEDIUM = 13
    LENGTH_THRESHOLD_HIGH = 19
    LENGTH_THRESHOLD_VERY_HIGH = 25
    SCORE_STRUCTURE_LENGTH_MEDIUM = 0.25
    SCORE_STRUCTURE_LENGTH_HIGH = 0.50
    SCORE_STRUCTURE_LENGTH_VERY_HIGH = 0.75

    HYPHEN_COUNT_THRESHOLD_MEDIUM = 2
    HYPHEN_COUNT_THRESHOLD_HIGH = 3
    HYPHEN_COUNT_THRESHOLD_VERY_HIGH = 4
    SCORE_STRUCTURE_HYPHEN_COUNT_MEDIUM = 0.25
    SCORE_STRUCTURE_HYPHEN_COUNT_HIGH = 0.50
    SCORE_STRUCTURE_HYPHEN_COUNT_VERY_HIGH = 0.75

    DIGIT_COUNT_THRESHOLD_MEDIUM = 3
    DIGIT_COUNT_THRESHOLD_HIGH = 4
    DIGIT_COUNT_THRESHOLD_VERY_HIGH = 6
    SCORE_STRUCTURE_DIGIT_COUNT_MEDIUM = 0.20
    SCORE_STRUCTURE_DIGIT_COUNT_HIGH = 0.45
    SCORE_STRUCTURE_DIGIT_COUNT_VERY_HIGH = 0.70

    ALPHANUM_SWITCH_THRESHOLD_MEDIUM = 2
    ALPHANUM_SWITCH_THRESHOLD_HIGH = 4
    SCORE_STRUCTURE_ALPHANUM_MIX_MEDIUM = 0.30
    SCORE_STRUCTURE_ALPHANUM_MIX_HIGH = 0.60

    TOKEN_COUNT_THRESHOLD_MEDIUM = 3
    TOKEN_COUNT_THRESHOLD_HIGH = 4
    TOKEN_COUNT_THRESHOLD_VERY_HIGH = 5
    SCORE_STRUCTURE_TOKEN_COUNT_MEDIUM = 0.25
    SCORE_STRUCTURE_TOKEN_COUNT_HIGH = 0.50
    SCORE_STRUCTURE_TOKEN_COUNT_VERY_HIGH = 0.75

    SCORE_STRUCTURE_IPV4_HOST = 0.60
    STRUCTURE_COMBINATION_BOOST_TWO_SIGNALS = 0.06
    STRUCTURE_COMBINATION_BOOST_THREE_OR_MORE_SIGNALS = 0.12

    # --- Randomness ---
    VOWELS = {"a", "e", "i", "o", "u", "y"}

    # Raised from 6 → 8: prevents false positives on vowel-dropped but legitimate
    # short labels (e.g. "flickr", "scribd", "tumblr") that sit at exactly 6–7
    # alpha chars. Aligns this gate with the entropy/UCR minimum-length gates.
    MIN_ALPHA_LENGTH_FOR_VOWEL_RATIO = 8
    LOW_VOWEL_RATIO_THRESHOLD_MEDIUM = 0.20
    LOW_VOWEL_RATIO_THRESHOLD_HIGH = 0.12
    SCORE_RANDOMNESS_LOW_VOWEL_RATIO_MEDIUM = 0.25
    SCORE_RANDOMNESS_LOW_VOWEL_RATIO_HIGH = 0.50
    SCORE_RANDOMNESS_LOW_VOWEL_RATIO_VERY_HIGH = 0.70

    # All three thresholds raised by 1 (4→5, 5→6, 6→7): common English consonant
    # clusters top out at exactly 4 (e.g. "ngth" in "strengths", "mblr" in
    # "tumblr", "nstr" in "construct"). The old MEDIUM=4 incorrectly flagged
    # these as suspicious. Keysmash and DGA labels typically have runs ≥ 7–8,
    # so coverage on genuine random labels is unaffected.
    CONSONANT_RUN_THRESHOLD_MEDIUM = 5
    CONSONANT_RUN_THRESHOLD_HIGH = 6
    CONSONANT_RUN_THRESHOLD_VERY_HIGH = 7
    SCORE_RANDOMNESS_CONSONANT_RUN_MEDIUM = 0.25
    SCORE_RANDOMNESS_CONSONANT_RUN_HIGH = 0.50
    SCORE_RANDOMNESS_CONSONANT_RUN_VERY_HIGH = 0.70

    # Raised from 8 → 12: many common 8–11 char English words happen to use
    # all-unique characters (e.g. "graphite", "products", "birthdays") and
    # triggered VERY_HIGH despite being legitimate. Shorteners and keysmash
    # shorter than 12 chars are still caught by the vowel-ratio and
    # consonant-run scorers; the entropy scorer adds coverage for 8–11 chars
    # when its threshold is met.
    MIN_LENGTH_FOR_UNIQUE_CHAR_RATIO = 12
    UNIQUE_CHAR_RATIO_THRESHOLD_MEDIUM = 0.90
    UNIQUE_CHAR_RATIO_THRESHOLD_HIGH = 0.97
    SCORE_RANDOMNESS_UNIQUE_CHAR_RATIO_MEDIUM = 0.20
    SCORE_RANDOMNESS_UNIQUE_CHAR_RATIO_HIGH = 0.45
    SCORE_RANDOMNESS_UNIQUE_CHAR_RATIO_VERY_HIGH = 0.65

    # Shannon-Entropie-Schwellen (in Bit). Konservativ kalibriert: typische
    # englische Compound-Domains (z. B. "stackoverflow" ≈ 3.55 Bit) bleiben
    # unterhalb von MEDIUM. Erst sehr lange, beinahe gleichverteilte Labels
    # (DGA-/Keysmash-typisch) erreichen die höheren Stufen. Kürzere Keysmash-
    # Fälle werden weiterhin zuverlässig durch die übrigen Randomness-Scorer
    # (Vokal-Ratio, Konsonanten-Runs, Unique-Char-Ratio) und den Combination-
    # Boost erfasst.
    MIN_LENGTH_FOR_RANDOMNESS_ENTROPY = 8
    ENTROPY_THRESHOLD_MEDIUM = 3.6
    ENTROPY_THRESHOLD_HIGH = 3.85
    ENTROPY_THRESHOLD_VERY_HIGH = 4.0
    SCORE_RANDOMNESS_ENTROPY_MEDIUM = 0.20
    SCORE_RANDOMNESS_ENTROPY_HIGH = 0.45
    SCORE_RANDOMNESS_ENTROPY_VERY_HIGH = 0.65

    RANDOMNESS_COMBINATION_BOOST_TWO_SIGNALS = 0.10
    RANDOMNESS_COMBINATION_BOOST_THREE_SIGNALS = 0.20
    RANDOMNESS_COMBINATION_BOOST_FOUR_SIGNALS = 0.25

    # -------------------------------------------------------------------------

    def __init__(self):
        self.trusted_domains, self.trusted_labels, self.trusted_label_to_tlds = self._build_trusted_data()

        # ICU SpoofChecker for Unicode homograph normalization via getSkeleton().
        # A single instance is sufficient; getSkeleton / areConfusable are
        # read-only operations and safe for concurrent async use.
        self._spoof_checker = icu.SpoofChecker()

        # Instanz-lokaler Cache für die teure Unicode-Homograph-Normalisierung.
        self._unicode_norm_cache: dict[str, str] = {}
        for label in self.trusted_labels:
            self._normalize_unicode_homographs(label)

        self._trusted_label_skeletons: Set[str] = {
            self._normalize_unicode_homographs(t) for t in self.trusted_labels
        }

    def _build_trusted_data(self) -> tuple[Set[str], Set[str], dict[str, Set[str]]]:
        trusted_domains: Set[str] = set()
        trusted_labels: Set[str] = set()
        trusted_label_to_tlds: dict[str, Set[str]] = {}

        for domain in Globals.TRUSTWORTHY_DOMAINS.domains_list:
            if not domain:
                continue

            domain = domain.lower().strip()
            if not domain or domain in {"domain", "domains", "trusted_domain", "trusted_domains"}:
                continue

            trusted_domains.add(domain)

            parsed = parse_domain(domain)
            if not parsed or parsed.is_ip:
                continue

            if len(parsed.domain) >= self.MIN_BRAND_LABEL_LENGTH:
                trusted_labels.add(parsed.domain)

                if parsed.suffix:
                    trusted_label_to_tlds.setdefault(parsed.domain, set()).add(parsed.suffix)

        return trusted_domains, trusted_labels, trusted_label_to_tlds

    # -------------------------------------------------------------------------
    # Public entry point
    # -------------------------------------------------------------------------

    async def score_url(self, domain: str, scrape: ScrapeResult, scripts: List[str]) -> float:
        # scrape und scripts: aktuell ungenutzt, vorgesehen für
        # spätere Content-/Skript-basierte Signale (siehe ScoreResult v2).
        parsed = parse_domain(unicodedata.normalize("NFKC", domain))
        if not parsed:
            return 0.0

        invisible_score = self._score_invisible_unicode(parsed.host)
        if invisible_score > 0.0:
            return invisible_score

        if self._is_homograph_of_trusted_label(parsed):
            return self.SCORE_HOMOGRAPH_TRUSTED_BRAND

        if self._has_brand_on_punycode_tld(parsed):
            return self.SCORE_BRAND_PUNYCODE_TLD

        if parsed.is_ip:
            return 0.70

        brand_score = self._brand_in_domain_score(parsed)
        typo_score = self._typosquatting_score(parsed)
        structure_score = self._structure_score(parsed)
        randomness_score = self._randomness_score(parsed)

        final_score = (
            brand_score * self.WEIGHT_BRAND_ABUSE
            + typo_score * self.WEIGHT_TYPOSQUATTING
            + structure_score * self.WEIGHT_STRUCTURE
            + randomness_score * self.WEIGHT_RANDOMNESS
        )
        return min(max(final_score, 0.0), 1.0)

    # -------------------------------------------------------------------------
    # Helpers
    # -------------------------------------------------------------------------

    def _score_invisible_unicode(self, host: str) -> float:
        """Erkennt unsichtbare/Steuerzeichen im Hostnamen, die zur
        visuellen Tarnung von Domains genutzt werden.

        Hinweis: U+00AD (Soft-Hyphen) wird durch die NFKC-Normalisierung
        in score_url vor dem Parsing entfernt und ist hier nicht mehr
        erfassbar. Bewusst akzeptierte Limitation — die anderen beiden
        Zeichen (U+200D ZWJ, U+202E RTL-Override) bleiben durch NFKC
        unverändert und werden zuverlässig erkannt.
        """
        if any(c in self.INVISIBLE_UNICODE_CHARS for c in host):
            return self.SCORE_INVISIBLE_UNICODE
        return 0.0

    def _is_homograph_of_trusted_label(self, parsed: ParsedDomain) -> bool:
        """Prüft ob das SLD ein Unicode-Homograph einer bekannten Marke ist.

        Greift sowohl bei Punycode-SLDs (xn--...) als auch bei rohen Unicode-
        Formen; der ICU-Skeleton des dekodierten Labels muss einem Trusted-
        Label-Skeleton entsprechen, darf aber nicht mit dem kandidierenden
        Label selbst identisch sein (Schutz vor Fehlauslösung auf echten Marken).
        """
        candidate_label = parsed.domain
        if not candidate_label:
            return False
        decoded = self._try_punycode_decode_label(candidate_label)
        if decoded and decoded != candidate_label:
            skeleton = self._normalize_unicode_homographs(decoded)
            if skeleton in self._trusted_label_skeletons and skeleton != candidate_label:
                return True
        if self._contains_non_ascii(candidate_label):
            skeleton = self._normalize_unicode_homographs(candidate_label)
            if skeleton in self._trusted_label_skeletons and skeleton != candidate_label:
                return True
        return False

    def _has_brand_on_punycode_tld(self, parsed: ParsedDomain) -> bool:
        """Prüft ob eine bekannte Marke auf einer Punycode-kodierten TLD liegt."""
        if not parsed.suffix or not parsed.suffix.startswith("xn--"):
            return False
        if parsed.domain not in self.trusted_labels:
            return False
        decoded_suffix = self._try_punycode_decode_label(parsed.suffix)
        if decoded_suffix is None:
            decoded_suffix = parsed.suffix
        trusted_tlds = self.trusted_label_to_tlds.get(parsed.domain, set())
        return decoded_suffix not in trusted_tlds
