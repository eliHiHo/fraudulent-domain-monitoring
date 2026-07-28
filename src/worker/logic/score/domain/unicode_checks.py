from typing import Optional

import icu

# Module-level ICU constants used in script-detection hot paths.
# UScriptCode.COMMON (0): digits, punctuation, symbols shared across scripts.
# UScriptCode.INHERITED (1): combining marks that inherit the script of their base char.
# Both are ignored when deciding whether a string mixes scripts.
_SCRIPT_COMMON = icu.UScriptCode.COMMON
_SCRIPT_INHERITED = icu.UScriptCode.INHERITED


class _UnicodeMixin:
    """Unicode/Punycode/homograph detection methods."""

    def _normalize_unicode_homographs(self, text: str) -> str:
        """
        Normalisiert Unicode-Zeichen, sodass visuell gleiche Zeichen (z. B. kyrillisch vs. lateinisch) gleich behandelt werden.

        Nutzen: Erkennung von Homograph-Angriffen wie "pаypal" vs "paypal".
        Das Ergebnis ist nur für Vergleiche gedacht, nicht menschenlesbar.
        """
        if not text:
            return ""

        cached = self._unicode_norm_cache.get(text)
        if cached is not None:
            return cached

        try:
            result = str(self._spoof_checker.getSkeleton(0, text.lower()))
        except Exception:
            result = text.lower()

        # Unbounded-Growth-Schutz: Cache leeren wenn er die Kapazitätsgrenze
        # erreicht. 4096 ist für realistische Trusted-Label-Mengen + typische
        # Worker-Laufzeiten reichlich bemessen.
        if len(self._unicode_norm_cache) >= 4096:
            self._unicode_norm_cache.clear()
        self._unicode_norm_cache[text] = result
        return result

    def _try_punycode_decode_label(self, label: str) -> Optional[str]:
        """Decodiert ein einzelnes IDN-Label (xn--...) zur Unicode-Form.

        Gibt ``None`` zurück, wenn das Label kein IDN-Label ist oder die
        Dekodierung fehlschlägt (malformed input, nicht-ACE-Sequenz, etc.).
        """
        if not label or not label.startswith("xn--"):
            return None
        try:
            decoded = label.encode("ascii").decode("idna")
        except (UnicodeError, UnicodeDecodeError, LookupError, ValueError):
            return None
        if not decoded or decoded == label:
            return None
        return decoded.lower()

    def _contains_non_ascii(self, text: str) -> bool:
        return any(ord(c) > 127 for c in text)

    def _has_confusable_unicode_signal(self, text: str) -> bool:
        """
        Prüft, ob der String Nicht-ASCII-Zeichen enthält.

        Wird als schneller Filter genutzt, bevor teurere Unicode-Checks ausgeführt werden.
        ASCII-Fälle (z. B. 0 ↔ o) werden separat über OCR behandelt.
        """
        return self._contains_non_ascii(text)

    def _has_mixed_script_signal(self, text: str) -> bool:
        """
        Prüft, ob ein String mehrere Schriftsysteme mischt (z. B. Latein + Kyrillisch).

        Zahlen und Sonderzeichen werden ignoriert.
        Wird genutzt, um Homograph-Angriffe zu erkennen.
        """
        if not text:
            return False
        scripts: set[int] = set()
        for char in text:
            code = icu.Script.getScript(ord(char)).getScriptCode()
            if code not in (_SCRIPT_COMMON, _SCRIPT_INHERITED):
                scripts.add(code)
                if len(scripts) > 1:
                    return True
        return False
