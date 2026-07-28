from abc import ABC, abstractmethod
from typing import List, Callable, Optional
from shared.persistence.objects import (
    Order,
    OrderLog,
    SimilarityResult,
    ScrapeResult,
    ScoreResult,
)


class DBAdapter(ABC):
    @abstractmethod
    def __init__(self, allow_setup: bool):
        """Open the DB and optionally allow initial setup if missing"""
        pass

    @abstractmethod
    def close(self):
        """Close connection"""
        pass

    @abstractmethod
    def init_db(self):
        """create all required tables"""
        pass

    @abstractmethod
    def wipe_db(self):
        """delete all tables"""
        pass

    @abstractmethod
    def create_order(self, domain, is_trustworthy: bool) -> Order:
        """Add an order to the order queue; Returns its instance"""
        pass

    @abstractmethod
    def get_order(self, id) -> Optional[Order]:
        """Get an order from its id"""
        pass

    @abstractmethod
    def get_orders(self) -> List[Order]:
        """Return all queue items with next in line item at the front"""
        pass

    @abstractmethod
    def claim_order(self, worker_id: int) -> Optional[Order]:
        """Sets queue entry assigned id to @id and returns the item"""
        pass

    @abstractmethod
    def fulfil_order(
        self,
        order: Order,
        scrape_result: ScrapeResult,
        score_result: ScoreResult,
        similarity_results: List[SimilarityResult],
    ) -> Order:
        """Remove order from queue, store scrape and score result objects"""
        pass

    @abstractmethod
    def get_log(self, order: Order) -> Optional[OrderLog]:
        """Get the order log of an order"""
        pass

    @abstractmethod
    def update_log(
        self,
        order: Order,
        update_callback: Callable[[str, bool], tuple[str, bool]],
    ) -> OrderLog:
        """Update the log entry of an order"""
        pass

    @abstractmethod
    def get_scrape(self, id) -> Optional[ScrapeResult]:
        """Get a scrape from its id"""
        pass

    @abstractmethod
    def get_scrape_from_order(self, order_id) -> Optional[ScrapeResult]:
        """Get a scrape from its order id"""
        pass

    @abstractmethod
    def get_scrapes(self, domain: str) -> List[ScrapeResult]:
        """get a list of scrapes for a target, ordered by date in ascending order"""
        pass

    @abstractmethod
    def get_trustworthy_domains(self) -> List[str]:
        """get a list of the most recent trustworthy domains"""
        pass

    def get_stale_scrapes(max_age, only_trustworthy, only_non_trustworthy) -> List[ScrapeResult]:
        """get a list of the single newest scrape per domain if it is older than max_age seconds"""
        pass

    @abstractmethod
    def get_recent_trustworthy_scrapes(self) -> List[ScrapeResult]:
        """get a list of the most recent trustworthy scrapes"""
        pass

    @abstractmethod
    def get_score_from_order(self, order_id) -> Optional[ScoreResult]:
        """Get a score from its order id"""
        pass

    @abstractmethod
    def get_similarities_for_scrape(self, scrape_id: int) -> List[SimilarityResult]:
        """Get similarities that involve a scrape id"""
        pass
