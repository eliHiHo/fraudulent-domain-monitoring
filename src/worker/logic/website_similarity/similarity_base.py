from abc import ABC, abstractmethod
from PIL import Image


class AbstractSimilarityScorer(ABC):
    @abstractmethod
    def score(self, image1: Image.Image, image2: Image.Image) -> float:
        """Return similarity score in [0, 1]."""
        pass
