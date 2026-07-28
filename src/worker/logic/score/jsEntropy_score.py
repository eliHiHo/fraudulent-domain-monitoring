import math
from collections import Counter
from typing import List

from shared.logic.logger import LogLevel
from worker.logic.globals import Globals
from worker.logic.score.scorerBase import ScorerBase, ScrapeResult


class JSEntropyScore(ScorerBase):
    """
    JS entropy-based risk scoring (single-signal model).

    0.0 = structured / normal JS
    1.0 = highly random / obfuscated JS
    """

    # -----------------------------
    # Shannon entropy
    # -----------------------------
    def _shannon_entropy(self, data: str) -> float:
        if not data:
            return 0.0

        freq = Counter(data)
        length = len(data)

        entropy = 0.0
        for count in freq.values():
            p = count / length
            if p > 0:
                entropy -= p * math.log2(p)

        return entropy

    # -----------------------------
    # Weighted chunk entropy (stable signal)
    # -----------------------------
    def _chunk_entropy(self, data: str) -> float:
        if len(data) < 50:
            return self._shannon_entropy(data)

        chunk_size = min(150, max(50, len(data) // 20))

        chunks = [
            data[i:i + chunk_size]
            for i in range(0, len(data), chunk_size)
        ]

        weighted_entropy = 0.0
        total_weight = 0

        for chunk in chunks:
            if not chunk:
                continue

            weight = len(chunk)
            entropy = self._shannon_entropy(chunk)

            weighted_entropy += entropy * weight
            total_weight += weight

        return weighted_entropy / total_weight if total_weight else 0.0

    # -----------------------------
    # JS extraction (deterministic)
    # -----------------------------
    def _extract_js(self, scripts: List[str]) -> str:
        return "\n".join(
            sorted(s for s in scripts if s and len(s) > 20)
        )

    # -----------------------------
    # Cleanup (minimal, entropy-safe)
    # -----------------------------
    def _clean(self, code: str) -> str:
        if not code:
            return ""

        code = code.replace("\x00", "").replace("\r", "")

        return "".join(c for c in code if not c.isspace())

    # -----------------------------
    # Normalization (single source of truth)
    # -----------------------------
    def _normalize_entropy(self, entropy: float) -> float:
        """
        Normalize entropy to [0,1] using theoretical max entropy
        for byte-like distribution.
        """
        max_entropy = math.log2(256)

        if max_entropy == 0:
            return 0.0

        score = entropy / max_entropy

        return min(max(score, 0.0), 1.0)

    # -----------------------------
    # Main scoring function
    # -----------------------------
    async def score_url(self, domain: str, scrape: ScrapeResult, scripts: List[str]) -> float:
        try:
            Globals.LOGGER.log_all(
                "worker/score/jsEntropy",
                LogLevel.DEBUG,
                f"scripts: {len(scripts)}",
            )

            js_code = self._extract_js(scripts)

            Globals.LOGGER.log_all(
                "worker/score/jsEntropy",
                LogLevel.DEBUG,
                f"len_js_code: {len(js_code)}",
            )

            if not js_code.strip():
                return 0.0

            js_code = self._clean(js_code)

            Globals.LOGGER.log_all(
                "worker/score/jsEntropy",
                LogLevel.DEBUG,
                f"len_js_code_clean: {len(js_code)}",
            )

            if not js_code:
                return 0.0

            entropy = self._chunk_entropy(js_code)
            Globals.LOGGER.log_all(
                "worker/score/jsEntropy",
                LogLevel.DEBUG,
                f"entropy: {entropy}",
            )
            score = self._normalize_entropy(entropy)

            return score

        except Exception:
            Globals.LOGGER.log_all(
                "worker/score/jsEntropy",
                LogLevel.FAIL,
                "[JSEntropyScore] error",
            )
            return 0.0