import cv2
import numpy as np
from PIL import Image

from worker.logic.website_similarity.similarity_base import AbstractSimilarityScorer
from worker.logic.website_similarity.similarity_policy import PHASH_MAX_DIST


class PHashScorer(AbstractSimilarityScorer):
    def _compute_hash(self, image: Image.Image) -> np.ndarray:
        gray = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2GRAY)
        resized = cv2.resize(gray, (32, 32), interpolation=cv2.INTER_AREA)
        dct = cv2.dct(np.float32(resized))
        dct_low = dct[:8, :8]
        dct_flat = dct_low.flatten()
        if dct_flat.size <= 1:
            median = 0.0
        else:
            median = float(np.median(dct_flat[1:]))
        return (dct_low > median).astype(np.uint8).flatten()

    def _hamming_distance(self, hash1: np.ndarray, hash2: np.ndarray) -> int:
        return int(np.count_nonzero(hash1 != hash2))

    def score(self, image1: Image.Image, image2: Image.Image) -> float:
        hash1 = self._compute_hash(image1)
        hash2 = self._compute_hash(image2)
        dist = self._hamming_distance(hash1, hash2)
        similarity = 1.0 - (dist / PHASH_MAX_DIST)
        return max(0.0, min(1.0, similarity))
