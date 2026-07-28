"""
Tests für den Webseiten-Ähnlichkeits-Vergleich.

Abgedeckte Akzeptanzkriterien:
- Unit-Tests für einzelne Vergleichsmetriken (pHash, Histogram, SSIM)
- Ähnliche Webseiten → hoher Score
- Stark unterschiedliche Webseiten → niedriger Score
- Farbpaletten-Vergleich stabil und reproduzierbar
- Layout-/Strukturvergleich erkennt grundlegende Unterschiede
- Feste HTML-/Snapshot-Fixtures (keine Live-Webseiten)
- Deterministisches Vergleichsergebnis
- Fehlerfälle korrekt behandelt
- Isoliert und ohne externe Netzwerkabhängigkeiten
"""

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import numpy as np
import pytest
from PIL import Image

from worker.logic.website_similarity.scorers.histogram_scorer import HistogramScorer
from worker.logic.website_similarity.scorers.p_hash_scorer import PHashScorer
from worker.logic.website_similarity.scorers.ssim_scorer import SSIMScorer
from worker.logic.website_similarity.website_similarity_handler import (
    WebsiteSimilarityHandler,
)
from shared.persistence.objects import ScrapeResult


# ---------------------------------------------------------------------------
# Fixtures — statische Bild-Helpers, keine Netzwerkabhängigkeit
# ---------------------------------------------------------------------------

def _solid_image(color: tuple[int, int, int], size: tuple[int, int] = (200, 200)) -> Image.Image:
    """Erstellt ein einfarbiges RGB-Bild."""
    img = Image.new("RGB", size, color=color)
    return img


def _gradient_image(size: tuple[int, int] = (200, 200)) -> Image.Image:
    """Erstellt ein horizontales Blau-nach-Schwarz-Verlaufsbild."""
    arr = np.zeros((size[1], size[0], 3), dtype=np.uint8)
    for x in range(size[0]):
        arr[:, x, 2] = int(255 * (1 - x / size[0]))  # Blaukanal
    return Image.fromarray(arr, "RGB")


def _checkerboard_image(size: tuple[int, int] = (200, 200), tile: int = 20) -> Image.Image:
    """Erstellt ein schwarz-weißes Schachbrettmuster."""
    arr = np.zeros((size[1], size[0], 3), dtype=np.uint8)
    for y in range(size[1]):
        for x in range(size[0]):
            if (x // tile + y // tile) % 2 == 0:
                arr[y, x] = [255, 255, 255]
    return Image.fromarray(arr, "RGB")


def _structured_image(seed: int = 0, size: tuple[int, int] = (200, 200)) -> Image.Image:
    """
    Erstellt ein Bild mit reicher Niedrigfrequenz-Struktur (zufällige Blöcke),
    das pHash zuverlässig unterscheiden kann.
    Degenerate Inputs (Vollfarbe, Schachbrett) sind für pHash ungeeignet,
    da ihre DCT-Signaturen trivial und schwer trennbar sind.
    """
    rng = np.random.default_rng(seed)
    arr = np.zeros((size[1], size[0], 3), dtype=np.uint8)
    block = 25
    for by in range(0, size[1], block):
        for bx in range(0, size[0], block):
            color = rng.integers(0, 256, 3, dtype=np.uint8)
            arr[by:by + block, bx:bx + block] = color
    return Image.fromarray(arr, "RGB")


def _noisy_version(image: Image.Image, seed: int = 42, strength: int = 8) -> Image.Image:
    """Gibt eine leicht verrauschte Version eines Bildes zurück (simuliert minimale Renderunterschiede)."""
    rng = np.random.default_rng(seed)
    arr = np.array(image).astype(np.int16)
    noise = rng.integers(-strength, strength + 1, arr.shape, dtype=np.int16)
    arr = np.clip(arr + noise, 0, 255).astype(np.uint8)
    return Image.fromarray(arr, "RGB")


def _blank_image(size: tuple[int, int] = (1, 1)) -> Image.Image:
    """Minimales 1×1-Bild für Edge-Cases."""
    return Image.new("RGB", size, color=(0, 0, 0))


# ---------------------------------------------------------------------------
# Hilfsfunktion für ScrapeResult-Mocks
# ---------------------------------------------------------------------------

def _make_scrape(domain: str = "example.com", scrape_id: int | None = 1) -> ScrapeResult:
    return ScrapeResult(url=domain, id=scrape_id, html_blob=b"")


# ===========================================================================
# 1. Unit-Tests – PHashScorer
# ===========================================================================

class TestPHashScorer:
    def setup_method(self):
        self.scorer = PHashScorer()

    # --- Selbst-Ähnlichkeit ---

    def test_identical_images_score_one(self):
        img = _solid_image((100, 149, 237))
        assert self.scorer.score(img, img) == 1.0

    # --- Ähnliche Bilder ---

    def test_similar_images_score_high(self):
        """
        Leicht verrauschte Version eines strukturreichen Bildes → hoher Score.
        Solid-Color-Bilder sind für pHash ungeeignet: ihre DCT-Koeffizienten
        sind nahezu null, sodass minimales Rauschen die Binarisierung komplett
        kippt. Ein Bild mit echter Niedrigfrequenz-Struktur ist stabil.
        """
        img = _structured_image(seed=1)
        noisy = _noisy_version(img, strength=5)
        score = self.scorer.score(img, noisy)
        assert score >= 0.7, f"Erwartet >= 0.7, erhalten {score:.3f}"

    def test_same_layout_different_color_score_moderate_to_high(self):
        """Gleiches Layout (Verlauf), nur andere Farbe → strukturell ähnlich."""
        img1 = _gradient_image()
        # Selbe Struktur, Farbkanäle rotiert
        arr = np.array(img1)
        arr2 = arr[:, :, ::-1].copy()  # BGR statt RGB
        img2 = Image.fromarray(arr2, "RGB")
        score = self.scorer.score(img1, img2)
        # pHash ist farbblindt (Graustufen), also sollten strukturgleiche Bilder
        # einen moderaten bis hohen Score liefern
        assert score >= 0.5, f"Erwartet >= 0.5, erhalten {score:.3f}"

    # --- Unterschiedliche Bilder ---

    def test_dissimilar_images_score_low(self):
        """
        Zwei strukturreiche Bilder mit komplett unterschiedlichem Blockinhalt →
        pHash erkennt unterschiedliche Niedrigfrequenz-Muster und liefert niedrigen Score.
        Solid-Color vs. Schachbrett ist für pHash ein Grenzfall: nach Graustufen-
        Konvertierung haben beide triviale DCT-Signaturen die sich ähneln können.
        """
        img1 = _structured_image(seed=10)
        img2 = _structured_image(seed=99)  # komplett andere Blockfarben
        score = self.scorer.score(img1, img2)
        assert score <= 0.6, f"Erwartet <= 0.6, erhalten {score:.3f}"

    # --- Determinismus ---

    def test_score_is_deterministic(self):
        img1 = _gradient_image()
        img2 = _checkerboard_image()
        assert self.scorer.score(img1, img2) == self.scorer.score(img1, img2)

    # --- Output-Bereich ---

    def test_score_within_bounds(self):
        img1 = _solid_image((0, 0, 0))
        img2 = _solid_image((255, 255, 255))
        score = self.scorer.score(img1, img2)
        assert 0.0 <= score <= 1.0

    # --- Edge-Cases ---

    def test_minimal_image_does_not_crash(self):
        img = _blank_image((1, 1))
        score = self.scorer.score(img, img)
        assert 0.0 <= score <= 1.0

    def test_non_square_image(self):
        img1 = _solid_image((128, 128, 128), size=(300, 100))
        img2 = _solid_image((128, 128, 128), size=(300, 100))
        score = self.scorer.score(img1, img2)
        assert score == 1.0


# ===========================================================================
# 2. Unit-Tests – HistogramScorer
# ===========================================================================

class TestHistogramScorer:
    def setup_method(self):
        self.scorer = HistogramScorer()

    # --- Selbst-Ähnlichkeit ---

    def test_identical_images_score_one(self):
        img = _solid_image((34, 139, 34))
        assert self.scorer.score(img, img) == 1.0

    # --- Farbpaletten-Ähnlichkeit ---

    def test_similar_color_palette_scores_high(self):
        """Zwei rote Bilder mit leicht unterschiedlichem Ton → ähnliche Palette."""
        img1 = _solid_image((220, 30, 30))
        img2 = _solid_image((200, 50, 40))
        score = self.scorer.score(img1, img2)
        assert score >= 0.7, f"Erwartet >= 0.7, erhalten {score:.3f}"

    def test_completely_different_colors_score_low(self):
        """Reines Rot vs. reines Blau → sehr unterschiedliche Farbpalette."""
        red = _solid_image((255, 0, 0))
        blue = _solid_image((0, 0, 255))
        score = self.scorer.score(red, blue)
        assert score <= 0.3, f"Erwartet <= 0.3, erhalten {score:.3f}"

    def test_black_vs_white_score_low(self):
        black = _solid_image((0, 0, 0))
        white = _solid_image((255, 255, 255))
        score = self.scorer.score(black, white)
        assert score <= 0.3, f"Erwartet <= 0.3, erhalten {score:.3f}"

    # --- Stabilität & Reproduzierbarkeit ---

    def test_score_is_reproducible(self):
        """Gleicher Input → gleicher Score bei mehreren Aufrufen."""
        img1 = _gradient_image()
        img2 = _checkerboard_image()
        scores = [self.scorer.score(img1, img2) for _ in range(5)]
        assert len(set(scores)) == 1, f"Score nicht deterministisch: {scores}"

    def test_score_symmetric(self):
        """score(A, B) == score(B, A)."""
        img1 = _solid_image((255, 100, 0))
        img2 = _solid_image((0, 100, 255))
        assert self.scorer.score(img1, img2) == self.scorer.score(img2, img1)

    # --- Output-Bereich ---

    def test_score_within_bounds(self):
        img1 = _gradient_image()
        img2 = _checkerboard_image()
        score = self.scorer.score(img1, img2)
        assert 0.0 <= score <= 1.0

    # --- Edge-Cases ---

    def test_minimal_image_does_not_crash(self):
        img = _blank_image((1, 1))
        score = self.scorer.score(img, img)
        assert 0.0 <= score <= 1.0


# ===========================================================================
# 3. Unit-Tests – SSIMScorer
# ===========================================================================

class TestSSIMScorer:
    def setup_method(self):
        self.scorer = SSIMScorer()

    # --- Selbst-Ähnlichkeit ---

    def test_identical_images_score_one(self):
        img = _solid_image((80, 160, 240))
        assert self.scorer.score(img, img) == 1.0

    # --- Strukturell ähnliche Bilder ---

    def test_slightly_noisy_image_scores_high(self):
        """Minimales Rauschen soll SSIM kaum beeinflussen."""
        img = _gradient_image()
        noisy = _noisy_version(img, strength=5)
        score = self.scorer.score(img, noisy)
        assert score >= 0.8, f"Erwartet >= 0.8, erhalten {score:.3f}"

    # --- Strukturell unterschiedliche Bilder ---

    def test_landing_page_vs_blog_layout_scores_low(self):
        """
        Simuliert Landingpage (großer einfarbiger Hero-Block)
        vs. Blog (dichtes Schachbrettmuster = viele kleine Elemente).
        """
        landing_page = _solid_image((245, 245, 245))
        blog = _checkerboard_image(tile=10)
        score = self.scorer.score(landing_page, blog)
        assert score <= 0.4, f"Erwartet <= 0.4, erhalten {score:.3f}"

    def test_different_structure_scores_low(self):
        """Verlaufsbild vs. Schachbrett → strukturell sehr verschieden."""
        img1 = _gradient_image()
        img2 = _checkerboard_image()
        score = self.scorer.score(img1, img2)
        assert score <= 0.5, f"Erwartet <= 0.5, erhalten {score:.3f}"

    # --- Verschiedene Auflösungen ---

    def test_different_sizes_handled_gracefully(self):
        """SSIM soll auch bei unterschiedlichen Auflösungen nicht crashen."""
        img1 = _solid_image((128, 128, 128), size=(200, 200))
        img2 = _solid_image((128, 128, 128), size=(300, 150))
        score = self.scorer.score(img1, img2)
        assert 0.0 <= score <= 1.0

    # --- Determinismus ---

    def test_score_is_deterministic(self):
        img1 = _gradient_image()
        img2 = _checkerboard_image()
        assert self.scorer.score(img1, img2) == self.scorer.score(img1, img2)

    # --- Fehlerbehandlung ---

    def test_minimal_image_returns_valid_score(self):
        """1×1-Bild darf nicht crashen; SSIM-Fehler → 0.0."""
        img = _blank_image((1, 1))
        score = self.scorer.score(img, img)
        assert 0.0 <= score <= 1.0


# ===========================================================================
# 4. Cross-Scorer-Tests — Konsistenz über alle Metriken
# ===========================================================================

class TestCrossScorer:
    """Übergreifende Tests, die alle drei Scorer gleichzeitig prüfen."""

    SCORERS = [PHashScorer(), HistogramScorer(), SSIMScorer()]

    @pytest.mark.parametrize("scorer", SCORERS)
    def test_self_similarity_is_one_for_all_scorers(self, scorer):
        img = _solid_image((123, 45, 67))
        assert scorer.score(img, img) == 1.0

    @pytest.mark.parametrize("scorer", SCORERS)
    def test_score_always_in_unit_interval(self, scorer):
        # _structured_image liefert reichhaltige Niedrigfrequenz-Struktur,
        # die für alle drei Scorer aussagekräftige Ergebnisse produziert.
        img1 = _structured_image(seed=0)
        img2 = _structured_image(seed=99)
        score = scorer.score(img1, img2)
        assert 0.0 <= score <= 1.0, f"{scorer.__class__.__name__}: Score {score} außerhalb [0,1]"

    @pytest.mark.parametrize("scorer", SCORERS)
    def test_all_scorers_deterministic(self, scorer):
        img1 = _structured_image(seed=1)
        img2 = _solid_image((200, 100, 50))
        s1 = scorer.score(img1, img2)
        s2 = scorer.score(img1, img2)
        assert s1 == s2, f"{scorer.__class__.__name__}: {s1} != {s2}"


# ===========================================================================
# 5. Integrationstests – WebsiteSimilarityHandler (gemockt, kein Netzwerk)
# ===========================================================================

class TestWebsiteSimilarityHandlerIntegration:
    """
    Testet den vollständigen Handler-Flow ohne echte Netzwerkaufrufe.
    WebsiteRenderer und DB werden gemockt.
    """

    def _make_handler_with_mocks(
        self,
        current_image: Image.Image,
        trusted_image: Image.Image,
        trusted_scrapes: list,
    ) -> WebsiteSimilarityHandler:
        handler = WebsiteSimilarityHandler()

        # Renderer gibt kontrollierte Bilder zurück
        handler.renderer = MagicMock()
        handler.renderer.render_to_image = AsyncMock(side_effect=[current_image, trusted_image])

        return handler

    @pytest.mark.asyncio
    async def test_identical_pages_produce_results(self):
        """Zwei identische gerenderte Seiten → mindestens ein Ergebnis."""
        img = _solid_image((200, 200, 200))
        trusted = _make_scrape(domain="trusted.example.com", scrape_id=1)

        handler = WebsiteSimilarityHandler()
        handler.renderer = MagicMock()
        handler.renderer.render_to_image = AsyncMock(return_value=img)

        with patch(
            "worker.logic.website_similarity.website_similarity_handler.Globals"
        ) as mock_globals:
            mock_globals.DB.get_recent_trustworthy_scrapes.return_value = [trusted]
            mock_globals.LOGGER.log_all = MagicMock()

            scrape = _make_scrape(domain="current.example.com", scrape_id=None)
            results = await handler.compare_with_trusted(scrape)

        assert isinstance(results, list)
        assert len(results) >= 1
        assert results[0].website_similarity >= 80

    @pytest.mark.asyncio
    async def test_no_trusted_scrapes_returns_empty(self):
        """Keine bekannten vertrauenswürdigen Seiten → leere Ergebnisliste."""
        handler = WebsiteSimilarityHandler()
        handler.renderer = MagicMock()
        handler.renderer.render_to_image = AsyncMock(return_value=_solid_image((0, 0, 0)))

        with patch(
            "worker.logic.website_similarity.website_similarity_handler.Globals"
        ) as mock_globals:
            mock_globals.DB.get_recent_trustworthy_scrapes.return_value = []
            mock_globals.LOGGER.log_all = MagicMock()

            scrape = _make_scrape()
            results = await handler.compare_with_trusted(scrape)

        assert results == []

    @pytest.mark.asyncio
    async def test_dissimilar_pages_filtered_out(self):
        """
        Sehr unterschiedliche Seiten sollen Stage-1 nicht bestehen
        und damit nicht in den Ergebnissen erscheinen.
        """
        current_img = _solid_image((255, 0, 0))    # Rote Seite
        trusted_img = _checkerboard_image()        # Strukturell komplett anders

        trusted = _make_scrape(domain="trusted.example.com", scrape_id=2)

        handler = WebsiteSimilarityHandler()
        handler.renderer = MagicMock()
        # Erster Aufruf → current, zweiter → trusted
        handler.renderer.render_to_image = AsyncMock(
            side_effect=[current_img, trusted_img]
        )

        with patch(
            "worker.logic.website_similarity.website_similarity_handler.Globals"
        ) as mock_globals:
            mock_globals.DB.get_recent_trustworthy_scrapes.return_value = [trusted]
            mock_globals.LOGGER.log_all = MagicMock()

            scrape = _make_scrape(domain="current.example.com", scrape_id=None)
            results = await handler.compare_with_trusted(scrape)

        # Stark unterschiedliche Seiten sollen keinen Treffer liefern
        assert results == [] or all(r.website_similarity < 50 for r in results)

    @pytest.mark.asyncio
    async def test_render_failure_returns_empty(self):
        """Schlägt das Rendern der aktuellen Seite fehl → leere Liste, kein Crash."""
        handler = WebsiteSimilarityHandler()
        handler.renderer = MagicMock()
        handler.renderer.render_to_image = AsyncMock(side_effect=Exception("Render-Fehler"))

        trusted = _make_scrape()

        with patch(
            "worker.logic.website_similarity.website_similarity_handler.Globals"
        ) as mock_globals:
            mock_globals.DB.get_recent_trustworthy_scrapes.return_value = [trusted]
            mock_globals.LOGGER.log_all = MagicMock()

            scrape = _make_scrape(domain="broken.example.com", scrape_id=None)
            results = await handler.compare_with_trusted(scrape)

        assert results == []

    @pytest.mark.asyncio
    async def test_trusted_render_failure_is_skipped(self):
        """
        Schlägt das Rendern einer vertrauenswürdigen Seite fehl,
        soll diese übersprungen werden ohne den gesamten Flow zu unterbrechen.
        """
        current_img = _solid_image((100, 100, 100))
        trusted_ok = _make_scrape(domain="ok.example.com", scrape_id=10)
        trusted_broken = _make_scrape(domain="broken.example.com", scrape_id=11)

        handler = WebsiteSimilarityHandler()
        handler.renderer = MagicMock()

        async def render_side_effect(domain):
            if domain == "broken.example.com":
                raise Exception("Render-Fehler")
            return current_img

        handler.renderer.render_to_image = AsyncMock(side_effect=render_side_effect)

        with patch(
            "worker.logic.website_similarity.website_similarity_handler.Globals"
        ) as mock_globals:
            mock_globals.DB.get_recent_trustworthy_scrapes.return_value = [
                trusted_ok,
                trusted_broken,
            ]
            mock_globals.LOGGER.log_all = MagicMock()

            scrape = _make_scrape(domain="current.example.com", scrape_id=None)
            # Darf nicht werfen
            results = await handler.compare_with_trusted(scrape)

        assert isinstance(results, list)

    @pytest.mark.asyncio
    async def test_trusted_image_is_cached(self):
        """
        Dieselbe trusted_scrape.id soll beim zweiten Aufruf nicht neu gerendert werden.
        """
        img = _solid_image((50, 100, 150))
        trusted = _make_scrape(domain="cached.example.com", scrape_id=99)

        handler = WebsiteSimilarityHandler()
        handler.renderer = MagicMock()
        handler.renderer.render_to_image = AsyncMock(return_value=img)

        with patch(
            "worker.logic.website_similarity.website_similarity_handler.Globals"
        ) as mock_globals:
            mock_globals.DB.get_recent_trustworthy_scrapes.return_value = [trusted]
            mock_globals.LOGGER.log_all = MagicMock()

            scrape = _make_scrape()
            await handler.compare_with_trusted(scrape)
            await handler.compare_with_trusted(scrape)

        # render_to_image sollte für die trusted domain nur einmal aufgerufen worden sein
        trusted_render_calls = [
            call
            for call in handler.renderer.render_to_image.call_args_list
            if call.args and call.args[0].url == "cached.example.com"
        ]
        assert len(trusted_render_calls) == 1, (
            f"Trusted-Image wurde {len(trusted_render_calls)}× gerendert statt 1×"
        )