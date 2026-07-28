import re
from typing import List

from worker.logic.score.domain.domain_parsing import ParsedDomain


class _BrandAbuseMixin:
    """Brand-Abuse-Erkennungsmethoden."""

    def _tokenize_label(self, label: str) -> List[str]:
        return [t for t in re.split(r"[-_]+", label.lower()) if t]

    def _brand_in_domain_score(self, parsed: ParsedDomain, path: str = "") -> float:
        candidate_label = parsed.domain
        if not candidate_label:
            return 0.0
        candidate_tokens = self._tokenize_label(candidate_label)
        return max(
            self._score_brand_token_match(candidate_label, candidate_tokens),
            self._score_brand_with_suspicious_keyword(candidate_label, candidate_tokens),
            self._score_brand_affix(candidate_label, candidate_tokens),
            self._score_tld_relative_to_trusted_brand(parsed),
            self._score_subdomain_brand_abuse(parsed),
            self._score_brand_sld_tld_composition(parsed),
            self._score_tld_visual_similarity(parsed),
            self._score_brand_in_path(path, parsed),
            self._score_punycode_tld(parsed),
            self._score_brand_with_country_code(candidate_label, candidate_tokens),
        )

    def _score_punycode_tld(self, parsed: ParsedDomain) -> float:
        """Detects brand domains paired with a punycode-encoded TLD."""
        if not parsed.suffix or not parsed.suffix.startswith("xn--"):
            return 0.0
        if parsed.domain not in self.trusted_labels:
            return 0.0
        decoded_suffix = self._try_punycode_decode_label(parsed.suffix)
        if decoded_suffix is None:
            decoded_suffix = parsed.suffix
        trusted_tlds = self.trusted_label_to_tlds.get(parsed.domain, set())
        if decoded_suffix not in trusted_tlds:
            return self.SCORE_BRAND_PUNYCODE_TLD
        return 0.0

    def _score_brand_in_path(self, path: str, parsed: ParsedDomain) -> float:
        """Detects a trusted brand token in the URL path together with a suspicious keyword.

        Beide Bedingungen müssen erfüllt sein, damit FPs auf News-/Blog-URLs
        vermieden werden (z. B. reddit.com/r/news/paypal-fined/ bleibt sauber).
        """
        if not path or path == "/":
            return 0.0
        tokens = [t for t in re.split(r"[/\-_.]", path) if t]
        if not tokens:
            return 0.0
        has_keyword = any(t in self.SUSPICIOUS_BRAND_KEYWORDS for t in tokens)
        if not has_keyword:
            return 0.0
        for trusted_label in self.trusted_labels:
            if parsed.domain == trusted_label:
                continue
            if trusted_label in tokens:
                return self.SCORE_BRAND_IN_PATH
        return 0.0

    def _score_brand_with_country_code(self, candidate_label: str, candidate_tokens: List[str]) -> float:
        """Brand-Token zusammen mit einem Ländercode-Token, z. B. 'paypal-de'.

        Typisches DACH-Phishing-Pattern, das keinen Suspicious-Keyword auslöst.
        """
        for trusted_label in self.trusted_labels:
            if candidate_label == trusted_label:
                continue
            if trusted_label not in candidate_tokens:
                continue
            if any(t in self.BRAND_COUNTRY_CODES for t in candidate_tokens if t != trusted_label):
                return self.SCORE_BRAND_TOKEN_MATCH_WITH_COUNTRY_CODE
        return 0.0

    def _score_tld_visual_similarity(self, parsed: ParsedDomain) -> float:
        """Detects visually similar TLDs for exact brand matches, e.g. paypal.co, google.cm."""
        candidate_label = parsed.domain
        candidate_tld = parsed.suffix
        if not candidate_label or not candidate_tld:
            return 0.0
        if candidate_label not in self.trusted_labels:
            return 0.0
        trusted_tlds = self.trusted_label_to_tlds.get(candidate_label, set())
        for trusted_tld, lookalikes in self.TLD_SIMILARITY.items():
            if trusted_tld in trusted_tlds and candidate_tld in lookalikes:
                return self.SCORE_BRAND_TLD_VISUAL_SIMILARITY
        return 0.0

    def _score_brand_sld_tld_composition(self, parsed: ParsedDomain) -> float:
        """Detects brand split across SLD and TLD, e.g. payp.al → paypal, amaz.on → amazon."""
        if not parsed.domain or not parsed.suffix:
            return 0.0
        composed = parsed.domain + parsed.suffix.replace(".", "")
        if composed in self.trusted_labels:
            return self.SCORE_BRAND_SLD_TLD_COMPOSITION
        return 0.0

    def _score_brand_token_match(self, candidate_label: str, candidate_tokens: List[str]) -> float:
        """Brand erscheint als sauberes Token, z. B. 'paypal' in 'paypal-login'."""
        for trusted_label in self.trusted_labels:
            if candidate_label != trusted_label and trusted_label in candidate_tokens:
                return self.SCORE_BRAND_TOKEN_MATCH
        for short_label in self.SHORT_BRAND_LABELS:
            if candidate_label != short_label and short_label in candidate_tokens:
                return self.SCORE_BRAND_TOKEN_MATCH
        return 0.0

    def _score_brand_with_suspicious_keyword(self, candidate_label: str, candidate_tokens: List[str]) -> float:
        """Brand-Token oder Brand-Affix zusammen mit typischem Phishing-Begriff."""
        best = 0.0
        for trusted_label in self.trusted_labels:
            if candidate_label == trusted_label:
                continue
            has_keyword = self._contains_suspicious_keyword(candidate_tokens, trusted_label)
            if not has_keyword:
                has_keyword = self._contains_glued_suspicious_keyword(candidate_label, trusted_label)
            if not has_keyword:
                continue
            if trusted_label in candidate_tokens:
                best = max(best, self.SCORE_BRAND_TOKEN_MATCH_WITH_SUSPICIOUS_KEYWORD)
            elif candidate_label.startswith(trusted_label) or candidate_label.endswith(trusted_label):
                best = max(best, self.SCORE_BRAND_PREFIX_SUFFIX_MATCH_WITH_SUSPICIOUS_KEYWORD)
        return best

    def _contains_glued_suspicious_keyword(self, candidate_label: str, trusted_label: str) -> bool:
        """Detects a suspicious keyword glued directly to the brand without a separator."""
        if candidate_label.startswith(trusted_label):
            remainder = candidate_label[len(trusted_label):]
            if remainder in self.SUSPICIOUS_BRAND_KEYWORDS:
                return True
        if candidate_label.endswith(trusted_label):
            remainder = candidate_label[:-len(trusted_label)]
            if remainder in self.SUSPICIOUS_BRAND_KEYWORDS:
                return True
        return False

    def _score_brand_affix(self, candidate_label: str, candidate_tokens: List[str]) -> float:
        """Brand am Anfang oder Ende ohne eigenes Token, ohne suspicious keyword."""
        best = 0.0
        for trusted_label in self.trusted_labels:
            if candidate_label == trusted_label:
                continue
            if trusted_label in candidate_tokens:
                continue
            if self._contains_suspicious_keyword(candidate_tokens, trusted_label):
                continue
            if self._is_conservative_brand_affix_match(candidate_label, trusted_label):
                best = max(best, self.SCORE_BRAND_PREFIX_SUFFIX_MATCH)
        return best

    def _is_conservative_brand_affix_match(self, candidate_label: str, trusted_label: str) -> bool:
        if not candidate_label or not trusted_label:
            return False
        min_overhang = 5
        if candidate_label.startswith(trusted_label):
            return len(candidate_label) - len(trusted_label) >= min_overhang
        if candidate_label.endswith(trusted_label):
            return len(candidate_label) - len(trusted_label) >= min_overhang
        return False

    def _contains_suspicious_keyword(self, tokens: List[str], trusted_label: str) -> bool:
        return any(
            t in self.SUSPICIOUS_BRAND_KEYWORDS
            for t in tokens
            if t != trusted_label
        )

    def _score_tld_relative_to_trusted_brand(self, parsed: ParsedDomain) -> float:
        candidate_label = parsed.domain
        candidate_tld = parsed.suffix
        if not candidate_label or not candidate_tld:
            return 0.0

        best = 0.0
        for trusted_label, trusted_tlds in self.trusted_label_to_tlds.items():
            if len(trusted_label) < self.MIN_BRAND_LABEL_LENGTH:
                continue

            # Exakte Markenübereinstimmung, aber untypische TLD
            if candidate_label == trusted_label and candidate_tld not in trusted_tlds:
                best = max(best, self.SCORE_BRAND_ON_UNTRUSTED_TLD)
                continue

            # Typo-/Lookalike-Nähe + untypische TLD
            sim = self._similarity_ratio(candidate_label, trusted_label)
            if sim >= self.MEDIUM_SIMILARITY_THRESHOLD and candidate_tld not in trusted_tlds:
                best = max(best, self.SCORE_BRAND_TYPO_ON_UNTRUSTED_TLD)

        return best

    def _score_subdomain_brand_abuse(self, parsed: ParsedDomain) -> float:
        if not parsed.subdomain or not parsed.domain:
            return 0.0
        if parsed.domain in self.trusted_labels:
            return 0.0

        sub_parts = [p for p in parsed.subdomain.split(".") if p]
        if not sub_parts:
            return 0.0

        all_tokens: List[str] = []
        for part in sub_parts:
            all_tokens.extend(self._tokenize_label(part))
            decoded = self._try_punycode_decode_label(part)
            if decoded and decoded != part:
                normalized = self._normalize_unicode_homographs(decoded)
                all_tokens.extend(self._tokenize_label(normalized))

        if not all_tokens:
            return 0.0

        best = 0.0
        for trusted_label in self.trusted_labels:
            if len(trusted_label) < self.MIN_BRAND_LABEL_LENGTH:
                continue
            if trusted_label not in all_tokens:
                continue
            if self._contains_suspicious_keyword(all_tokens, trusted_label):
                best = max(best, self.SCORE_SUBDOMAIN_BRAND_ABUSE_WITH_SUSPICIOUS)
            else:
                best = max(best, self.SCORE_SUBDOMAIN_BRAND_ABUSE)
        return best
