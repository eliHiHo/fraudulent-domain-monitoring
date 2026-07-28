from typing import List

import jellyfish

from worker.logic.score.domain.domain_parsing import ParsedDomain
from worker.logic.score.domain.ocr import _ocr_normalize, _ocr_similarity, _ocr_read_label, _OCR_ENGINE_AVAILABLE


class _TyposquattingMixin:
    """Typosquatting-Erkennungsmethoden."""

    def _typosquatting_score(self, parsed: ParsedDomain) -> float:
        candidate_label = parsed.domain
        if not candidate_label or len(candidate_label) < self.MIN_TYPO_LABEL_LENGTH:
            return 0.0

        host = parsed.host

        # IDN/Punycode: wenn das Label eine IDN-ACE-Form ist, zusätzlich die
        # dekodierte Unicode-Form gegen die Trusted-Labels scoren.
        decoded_label = self._try_punycode_decode_label(candidate_label)

        comparison_labels: List[str] = [candidate_label]
        if decoded_label and decoded_label != candidate_label:
            comparison_labels.append(decoded_label)

        best = 0.0
        for comp_label in comparison_labels:
            comp_len = len(comp_label)
            if comp_len < self.MIN_TYPO_LABEL_LENGTH:
                continue
            for trusted_label in self.trusted_labels:
                t_len = len(trusted_label)
                if t_len < self.MIN_TYPO_LABEL_LENGTH:
                    continue
                if comp_label == trusted_label:
                    continue
                # Length-Pruning: Scorer mit realer Chance auf Treffer setzen
                # ähnlich lange Labels voraus (max. Edit-Distance, Confusables).
                if abs(t_len - comp_len) > self.MAX_TYPO_LENGTH_DIFF:
                    continue

                score = max(
                    self._score_typo_edit_distance(comp_label, trusted_label),
                    self._score_typo_transposition(comp_label, trusted_label),
                    self._score_typo_ocr_similarity(comp_label, trusted_label),
                    self._score_typo_ocr_engine(comp_label, trusted_label),
                    self._score_typo_unicode_homograph(comp_label, trusted_label),
                    self._score_typo_unicode_signal(host, comp_label, trusted_label),
                    self._score_typo_mixed_script(comp_label, trusted_label),
                    self._score_typo_similarity_ratio(comp_label, trusted_label),
                    self._score_typo_phonetic(comp_label, trusted_label),
                )
                if score > best:
                    best = score
                    if best >= 1.0:
                        return best
        return max(best, self._score_subdomain_typos(parsed))

    def _score_subdomain_typos(self, parsed: ParsedDomain) -> float:
        """Detects edit-distance-1 typos of trusted brands in subdomain labels."""
        if not parsed.subdomain or parsed.domain in self.trusted_labels:
            return 0.0
        sub_labels = [p for p in parsed.subdomain.split(".") if len(p) >= self.MIN_TYPO_LABEL_LENGTH]
        for sub_label in sub_labels:
            for trusted_label in self.trusted_labels:
                if len(trusted_label) < self.MIN_TYPO_LABEL_LENGTH:
                    continue
                if sub_label == trusted_label:
                    continue
                if abs(len(sub_label) - len(trusted_label)) > self.MAX_TYPO_LENGTH_DIFF:
                    continue
                if self._distance(sub_label, trusted_label) == 1:
                    return self.SCORE_SUBDOMAIN_TYPO
        return 0.0

    def _distance(self, a: str, b: str) -> int:
        """Levenshtein-Distanz zwischen zwei Strings."""
        return jellyfish.levenshtein_distance(a, b)

    def _similarity_ratio(self, a: str, b: str) -> float:
        if a == b:
            return 1.0
        if not a or not b:
            return 0.0
        max_len = max(len(a), len(b))
        return max(0.0, 1.0 - self._distance(a, b) / max_len)

    def _score_typo_ocr_similarity(self, candidate_label: str, trusted_label: str) -> float:
        """
        OCR-gewichtete Stringdistanz zur Erkennung visueller Verwechslungen (Leetspeak, Confusables).

        Kein echtes OCR — die Substitutionskosten basieren auf empirischen OCR-Verwechslungs-
        wahrscheinlichkeiten (ocr_stringdist-Bibliothek). Echtes Tesseract-OCR über ein
        gerendertes Label-Bild leistet _score_typo_ocr_engine.

        Ablauf:
        1. Multi-Char Confusables normalisieren (rn → m, vv → w, ...).
        2. OCR-gewichtete Levenshtein-Distanz nutzen (z. B. 0 ≈ o, 1 ≈ l).

        Je nach Ähnlichkeit wird ein hoher oder mittlerer Score vergeben.
        """
        if not candidate_label or not trusted_label or candidate_label == trusted_label:
            return 0.0
        nc = _ocr_normalize(candidate_label)
        nt = _ocr_normalize(trusted_label)
        sim = _ocr_similarity(nc, nt)
        if sim >= self.HIGH_SIMILARITY_THRESHOLD:
            return self.SCORE_TYPO_CONFUSABLE_EXACT
        if sim >= self.MEDIUM_SIMILARITY_THRESHOLD:
            return self.SCORE_TYPO_CONFUSABLE_CLOSE
        return 0.0

    def _score_typo_ocr_engine(self, candidate_label: str, trusted_label: str) -> float:
        """
        Erkennt visuelle Verwechslungen durch echtes Tesseract-OCR über ein gerendertes Domain-Label.

        Im Unterschied zu _score_typo_ocr_similarity (OCR-gewichtete Stringdistanz ohne echtes OCR)
        rendert diese Methode das kandidierte Label als Bild und lässt Tesseract OCR den Text lesen.
        Liest Tesseract ein bekanntes Marken-Label, ist das ein starkes visuelles Täuschungssignal.

        Gibt 0.0 zurück wenn Tesseract nicht installiert ist oder OCR fehlschlägt (fail-closed).
        OCR-Ergebnisse werden per lru_cache gecacht; jedes Label wird höchstens einmal gerendert.
        """
        if not candidate_label or not trusted_label or candidate_label == trusted_label:
            return 0.0
        if not _OCR_ENGINE_AVAILABLE:
            return 0.0
        ocr_result = _ocr_read_label(candidate_label)
        if not ocr_result:
            return 0.0
        if ocr_result == trusted_label:
            return self.SCORE_TYPO_OCR_ENGINE_EXACT
        if self._similarity_ratio(ocr_result, trusted_label) >= self.HIGH_SIMILARITY_THRESHOLD:
            return self.SCORE_TYPO_OCR_ENGINE_CLOSE
        return 0.0

    def _score_typo_edit_distance(self, candidate_label: str, trusted_label: str) -> float:
        if not candidate_label or not trusted_label or candidate_label == trusted_label:
            return 0.0
        d = self._distance(candidate_label, trusted_label)
        if d == 1:
            return self.SCORE_TYPO_DISTANCE_1
        if d == 2 and len(trusted_label) >= self.MIN_LENGTH_FOR_DISTANCE_2_SCORE:
            return self.SCORE_TYPO_DISTANCE_2
        return 0.0

    def _score_typo_transposition(self, candidate_label: str, trusted_label: str) -> float:
        """Erkennt genau eine benachbarte Zeichenvertauschung."""
        if not candidate_label or not trusted_label or candidate_label == trusted_label:
            return 0.0
        if len(candidate_label) != len(trusted_label):
            return 0.0
        diffs = [i for i, (c, t) in enumerate(zip(candidate_label, trusted_label)) if c != t]
        if len(diffs) != 2:
            return 0.0
        i, j = diffs
        if j != i + 1:
            return 0.0
        if candidate_label[i] == trusted_label[j] and candidate_label[j] == trusted_label[i]:
            return self.SCORE_TYPO_TRANSPOSITION
        return 0.0

    def _score_typo_unicode_homograph(self, candidate_label: str, trusted_label: str) -> float:
        """Unicode-Homographen über ICU-SpoofChecker-Skeleton-Normalisierung."""
        if not candidate_label or not trusted_label or candidate_label == trusted_label:
            return 0.0
        if not self._has_confusable_unicode_signal(candidate_label):
            return 0.0

        nc = self._normalize_unicode_homographs(candidate_label)
        nt = self._normalize_unicode_homographs(trusted_label)

        if nc == nt and nc != candidate_label:
            return self.SCORE_TYPO_UNICODE_HOMOGRAPH
        if self._distance(nc, nt) == 1:
            return self.SCORE_TYPO_UNICODE_HOMOGRAPH_CLOSE
        return 0.0

    def _score_typo_unicode_signal(self, host: str, candidate_label: str, trusted_label: str) -> float:
        """Unicode-/Punycode-Signal kombiniert mit Nähe zum Trusted-Label."""
        if not host or not candidate_label or not trusted_label or candidate_label == trusted_label:
            return 0.0

        has_punycode = "xn--" in host
        has_non_ascii = self._contains_non_ascii(candidate_label)
        has_confusable_signal = self._has_confusable_unicode_signal(candidate_label)

        if not has_punycode and not has_non_ascii and not has_confusable_signal:
            return 0.0

        nc = self._normalize_unicode_homographs(candidate_label)
        nt = self._normalize_unicode_homographs(trusted_label)

        result_score = self.SCORE_TYPO_PUNYCODE_SIGNAL if has_punycode else self.SCORE_TYPO_NON_ASCII_SIGNAL

        if nc == nt and nc != candidate_label:
            return result_score

        if self._similarity_ratio(nc, nt) >= self.MEDIUM_SIMILARITY_THRESHOLD:
            return result_score

        return 0.0

    def _score_typo_mixed_script(self, candidate_label: str, trusted_label: str) -> float:
        """Gemischte Schriftsysteme mit Nähe zum Trusted-Label."""
        if not candidate_label or not trusted_label or candidate_label == trusted_label:
            return 0.0
        if not self._has_mixed_script_signal(candidate_label):
            return 0.0

        nc = self._normalize_unicode_homographs(candidate_label)
        nt = self._normalize_unicode_homographs(trusted_label)

        if nc == nt and nc != candidate_label:
            return self.SCORE_TYPO_MIXED_SCRIPT
        if self._similarity_ratio(nc, nt) >= self.MEDIUM_SIMILARITY_THRESHOLD:
            return self.SCORE_TYPO_MIXED_SCRIPT
        return 0.0

    def _score_typo_phonetic(self, candidate_label: str, trusted_label: str) -> float:
        """
        Erkennt Domains, die gleich klingen wie bekannte Marken (phonetische Ähnlichkeit).

        Nutzt Metaphone, um Wörter in Lautcodes umzuwandeln und zu vergleichen.
        Nur ein Zusatzsignal, da es schnell False Positives geben kann.
        """
        if not candidate_label or not trusted_label or candidate_label == trusted_label:
            return 0.0
        if jellyfish.metaphone(candidate_label) == jellyfish.metaphone(trusted_label):
            return self.SCORE_TYPO_PHONETIC
        return 0.0

    def _score_typo_similarity_ratio(self, candidate_label: str, trusted_label: str) -> float:
        """
        Fallback für sehr ähnliche Domains.

        Wird nur genutzt, wenn:
        - beide Labels lang genug sind
        - ähnliche Länge haben
        - gleich anfangen
        - sehr hohe Ähnlichkeit besteht

        Dient als Zusatzsignal, um Typos zu erkennen, die andere Checks nicht finden.
        """
        if not candidate_label or not trusted_label or candidate_label == trusted_label:
            return 0.0
        if len(candidate_label) < self.MIN_LENGTH_FOR_SIMILARITY_FALLBACK:
            return 0.0
        if len(trusted_label) < self.MIN_LENGTH_FOR_SIMILARITY_FALLBACK:
            return 0.0
        if abs(len(candidate_label) - len(trusted_label)) > self.MAX_LENGTH_DIFF_FOR_SIMILARITY:
            return 0.0
        if candidate_label[0] != trusted_label[0]:
            return 0.0

        sim = self._similarity_ratio(candidate_label, trusted_label)
        if sim >= self.HIGH_SIMILARITY_THRESHOLD:
            return self.SCORE_TYPO_SIMILARITY_HIGH
        return 0.0
