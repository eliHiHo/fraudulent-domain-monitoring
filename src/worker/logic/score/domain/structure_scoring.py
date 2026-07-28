import math
from typing import List

from worker.logic.score.domain.domain_parsing import ParsedDomain


class _StructureMixin:
    """Struktur- und Randomness-Erkennungsmethoden."""

    # -------------------------------------------------------------------------
    # Structure
    # -------------------------------------------------------------------------

    def _structure_score(self, parsed: ParsedDomain) -> float:
        label = parsed.domain
        if not label:
            return 0.0
        scores = [
            self._score_structure_domain_length(label),
            self._score_structure_hyphen_count(label),
            self._score_structure_digit_count(label),
            self._score_structure_alphanumeric_mixture(label),
            self._score_structure_token_count(label),
        ]
        base = max(scores)
        active = sum(1 for s in scores if s > 0.0)
        if active >= 3:
            boost = self.STRUCTURE_COMBINATION_BOOST_THREE_OR_MORE_SIGNALS
        elif active >= 2:
            boost = self.STRUCTURE_COMBINATION_BOOST_TWO_SIGNALS
        else:
            boost = 0.0
        return min(base + boost, 1.0)

    def _score_structure_domain_length(self, label: str) -> float:
        if not label:
            return 0.0
        n = len(label)
        if n >= self.LENGTH_THRESHOLD_VERY_HIGH:
            return self.SCORE_STRUCTURE_LENGTH_VERY_HIGH
        if n >= self.LENGTH_THRESHOLD_HIGH:
            return self.SCORE_STRUCTURE_LENGTH_HIGH
        if n >= self.LENGTH_THRESHOLD_MEDIUM:
            return self.SCORE_STRUCTURE_LENGTH_MEDIUM
        return 0.0

    def _score_structure_hyphen_count(self, label: str) -> float:
        if not label:
            return 0.0
        n = label.count("-")
        if n >= self.HYPHEN_COUNT_THRESHOLD_VERY_HIGH:
            return self.SCORE_STRUCTURE_HYPHEN_COUNT_VERY_HIGH
        if n >= self.HYPHEN_COUNT_THRESHOLD_HIGH:
            return self.SCORE_STRUCTURE_HYPHEN_COUNT_HIGH
        if n >= self.HYPHEN_COUNT_THRESHOLD_MEDIUM:
            return self.SCORE_STRUCTURE_HYPHEN_COUNT_MEDIUM
        return 0.0

    def _score_structure_digit_count(self, label: str) -> float:
        if not label:
            return 0.0
        n = sum(1 for c in label if c.isdigit())
        if n >= self.DIGIT_COUNT_THRESHOLD_VERY_HIGH:
            return self.SCORE_STRUCTURE_DIGIT_COUNT_VERY_HIGH
        if n >= self.DIGIT_COUNT_THRESHOLD_HIGH:
            return self.SCORE_STRUCTURE_DIGIT_COUNT_HIGH
        if n >= self.DIGIT_COUNT_THRESHOLD_MEDIUM:
            return self.SCORE_STRUCTURE_DIGIT_COUNT_MEDIUM
        return 0.0

    def _score_structure_alphanumeric_mixture(self, label: str) -> float:
        """Zählt Wechsel zwischen Buchstaben- und Ziffernblöcken."""
        if not label:
            return 0.0
        if not any(c.isalpha() for c in label) or not any(c.isdigit() for c in label):
            return 0.0
        switches = 0
        prev = None
        for c in label:
            cur = "alpha" if c.isalpha() else ("digit" if c.isdigit() else None)
            if cur and prev and cur != prev:
                switches += 1
            if cur:
                prev = cur
        if switches >= self.ALPHANUM_SWITCH_THRESHOLD_HIGH:
            return self.SCORE_STRUCTURE_ALPHANUM_MIX_HIGH
        if switches >= self.ALPHANUM_SWITCH_THRESHOLD_MEDIUM:
            return self.SCORE_STRUCTURE_ALPHANUM_MIX_MEDIUM
        return 0.0

    def _score_structure_token_count(self, label: str) -> float:
        if not label:
            return 0.0
        n = len(self._tokenize_label(label))
        if n >= self.TOKEN_COUNT_THRESHOLD_VERY_HIGH:
            return self.SCORE_STRUCTURE_TOKEN_COUNT_VERY_HIGH
        if n >= self.TOKEN_COUNT_THRESHOLD_HIGH:
            return self.SCORE_STRUCTURE_TOKEN_COUNT_HIGH
        if n >= self.TOKEN_COUNT_THRESHOLD_MEDIUM:
            return self.SCORE_STRUCTURE_TOKEN_COUNT_MEDIUM
        return 0.0

    # -------------------------------------------------------------------------
    # Randomness / Keysmash
    # -------------------------------------------------------------------------

    def _randomness_score(self, parsed: ParsedDomain) -> float:
        """Basiswert = stärkstes Einzelsignal, ergänzt durch Kombinations-Boost."""
        label = parsed.domain
        if not label:
            return 0.0
        scores = [
            self._score_randomness_low_vowel_ratio(label),
            self._score_randomness_long_consonant_runs(label),
            self._score_randomness_high_unique_char_ratio(label),
            self._score_randomness_entropy(label),
        ]
        base = max(scores)
        active = sum(1 for s in scores if s > 0.0)
        if active >= 4:
            boost = self.RANDOMNESS_COMBINATION_BOOST_FOUR_SIGNALS
        elif active >= 3:
            boost = self.RANDOMNESS_COMBINATION_BOOST_THREE_SIGNALS
        elif active >= 2:
            boost = self.RANDOMNESS_COMBINATION_BOOST_TWO_SIGNALS
        else:
            boost = 0.0
        return min(base + boost, 1.0)

    def _get_alpha_chars(self, text: str) -> List[str]:
        return [c.lower() for c in text if c.isalpha()]

    def _score_randomness_low_vowel_ratio(self, label: str) -> float:
        if not label:
            return 0.0
        alpha = self._get_alpha_chars(label)
        if len(alpha) < self.MIN_ALPHA_LENGTH_FOR_VOWEL_RATIO:
            return 0.0
        vowel_count = sum(1 for c in alpha if c in self.VOWELS)
        if vowel_count == 0:
            return self.SCORE_RANDOMNESS_LOW_VOWEL_RATIO_VERY_HIGH
        ratio = vowel_count / len(alpha)
        if ratio < self.LOW_VOWEL_RATIO_THRESHOLD_HIGH:
            return self.SCORE_RANDOMNESS_LOW_VOWEL_RATIO_HIGH
        if ratio < self.LOW_VOWEL_RATIO_THRESHOLD_MEDIUM:
            return self.SCORE_RANDOMNESS_LOW_VOWEL_RATIO_MEDIUM
        return 0.0

    def _max_consonant_run(self, text: str) -> int:
        max_run = current_run = 0
        for c in text.lower():
            if not c.isalpha():
                current_run = 0
            elif c in self.VOWELS:
                current_run = 0
            else:
                current_run += 1
                max_run = max(max_run, current_run)
        return max_run

    def _score_randomness_long_consonant_runs(self, label: str) -> float:
        if not label:
            return 0.0
        run = self._max_consonant_run(label)
        if run >= self.CONSONANT_RUN_THRESHOLD_VERY_HIGH:
            return self.SCORE_RANDOMNESS_CONSONANT_RUN_VERY_HIGH
        if run >= self.CONSONANT_RUN_THRESHOLD_HIGH:
            return self.SCORE_RANDOMNESS_CONSONANT_RUN_HIGH
        if run >= self.CONSONANT_RUN_THRESHOLD_MEDIUM:
            return self.SCORE_RANDOMNESS_CONSONANT_RUN_MEDIUM
        return 0.0

    def _get_relevant_randomness_chars(self, text: str) -> List[str]:
        return [c.lower() for c in text if c.isalnum()]

    def _score_randomness_high_unique_char_ratio(self, label: str) -> float:
        if not label:
            return 0.0
        chars = self._get_relevant_randomness_chars(label)
        if len(chars) < self.MIN_LENGTH_FOR_UNIQUE_CHAR_RATIO:
            return 0.0
        ratio = len(set(chars)) / len(chars)
        if ratio == 1.0:
            return self.SCORE_RANDOMNESS_UNIQUE_CHAR_RATIO_VERY_HIGH
        if ratio >= self.UNIQUE_CHAR_RATIO_THRESHOLD_HIGH:
            return self.SCORE_RANDOMNESS_UNIQUE_CHAR_RATIO_HIGH
        if ratio >= self.UNIQUE_CHAR_RATIO_THRESHOLD_MEDIUM:
            return self.SCORE_RANDOMNESS_UNIQUE_CHAR_RATIO_MEDIUM
        return 0.0

    def _shannon_entropy(self, text: str) -> float:
        """
        Berechnet die Shannon-Entropie eines Strings (nur Buchstaben und Zahlen, alles klein geschrieben).
        Verwendet nur Standard-Python und gibt 0.0 zurück, wenn der Input leer oder irrelevant ist.
        """
        if not text:
            return 0.0
        chars = [c.lower() for c in text if c.isalnum()]
        if not chars:
            return 0.0
        n = len(chars)
        counts: dict[str, int] = {}
        for c in chars:
            counts[c] = counts.get(c, 0) + 1
        return -sum((k / n) * math.log2(k / n) for k in counts.values())

    def _score_randomness_entropy(self, label: str) -> float:
        """
        Nutze Entropie, um zufällige Domains zu erkennen.

        Wird nur bei längeren Labels geprüft, damit kurze legitime Domains nicht falsch erkannt werden.
        Nur wirklich „random" aussehende Domains bekommen einen Score.
        """
        if not label:
            return 0.0
        chars = self._get_relevant_randomness_chars(label)
        if len(chars) < self.MIN_LENGTH_FOR_RANDOMNESS_ENTROPY:
            return 0.0
        entropy = self._shannon_entropy(label)
        if entropy >= self.ENTROPY_THRESHOLD_VERY_HIGH:
            return self.SCORE_RANDOMNESS_ENTROPY_VERY_HIGH
        if entropy >= self.ENTROPY_THRESHOLD_HIGH:
            return self.SCORE_RANDOMNESS_ENTROPY_HIGH
        if entropy >= self.ENTROPY_THRESHOLD_MEDIUM:
            return self.SCORE_RANDOMNESS_ENTROPY_MEDIUM
        return 0.0
