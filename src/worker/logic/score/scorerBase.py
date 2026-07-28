from abc import ABC, abstractmethod
from typing import List
from shared.persistence.objects import ScrapeResult

class ScorerBase(ABC):
    @abstractmethod
    async def score_url(
        self,
        domain: str,
        scrape: ScrapeResult,
        scripts: List[str] = None,
    ) -> float:
        pass
