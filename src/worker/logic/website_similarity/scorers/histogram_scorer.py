import cv2
import numpy as np
from PIL import Image

from worker.logic.website_similarity.similarity_base import AbstractSimilarityScorer


class HistogramScorer(AbstractSimilarityScorer):
    def _compute_histogram(self, image: Image.Image) -> np.ndarray:
        hsv = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2HSV)
        hist = cv2.calcHist([hsv], [0, 1, 2], None, [8, 8, 8], [0, 180, 0, 256, 0, 256])
        hist = cv2.normalize(hist, hist).flatten()
        return hist

    def score(self, image1: Image.Image, image2: Image.Image) -> float:
        hist1 = self._compute_histogram(image1)
        hist2 = self._compute_histogram(image2)
        dist = cv2.compareHist(hist1, hist2, cv2.HISTCMP_BHATTACHARYYA)
        similarity = 1.0 - float(dist)
        return max(0.0, min(1.0, similarity))
