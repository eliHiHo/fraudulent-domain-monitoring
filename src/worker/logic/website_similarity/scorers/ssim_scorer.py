import traceback

import cv2
import numpy as np
from PIL import Image
from skimage.metrics import structural_similarity

from shared.logic.logger import LogLevel
from worker.logic.globals import Globals
from worker.logic.website_similarity.similarity_base import AbstractSimilarityScorer


class SSIMScorer(AbstractSimilarityScorer):
    def _to_gray(self, image: Image.Image) -> np.ndarray:
        return cv2.cvtColor(np.array(image), cv2.COLOR_RGB2GRAY)

    def score(self, image1: Image.Image, image2: Image.Image) -> float:
        try:
            gray1 = self._to_gray(image1)
            gray2 = self._to_gray(image2)

            if gray1.shape != gray2.shape:
                gray2 = cv2.resize(gray2, (gray1.shape[1], gray1.shape[0]), interpolation=cv2.INTER_AREA)

            score = structural_similarity(gray1, gray2, data_range=255)
            return max(0.0, min(1.0, float(score)))
        except Exception:
            Globals.LOGGER.log_all(
                "worker/website_similarity",
                LogLevel.FAIL,
                f"SSIM failed: {traceback.format_exc()}",
            )
            return 0.0
