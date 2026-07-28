import time
from typing import List, Optional


class Order:
    def __eq__(self, other):
        return self.__dict__ == other.__dict__

    def __init__(self, url: str, is_trustworthy: bool, worker_id: int, is_finished: bool, id=None):
        """@id is from db and cannot be set manually"""
        self.url = url
        self.is_trustworthy = is_trustworthy
        self.is_finished = is_finished
        self.id = id
        self.worker_id = worker_id


class OrderLog:
    def __eq__(self, other):
        return self.__dict__ == other.__dict__

    def __init__(
        self,
        log: str,
        success: bool,
        id=None,
        order_id=None,
        scrape_id=None,
        score_id=None,
    ):
        """@id, @order_id, @scrape_id, @score_id cannot be set manually"""
        self.id = id
        self.order_id = order_id
        self.scrape_id = scrape_id
        self.score_id = score_id
        self.log = log
        self.success = success


class ScrapeResult:
    def __eq__(self, other):
        return self.__dict__ == other.__dict__

    def __init__(
        self,
        url: str,
        html_blob: str,
        timestamp=None,
        is_trustworthy=False,
        order_id=None,
        id=None,
    ):
        """@id, @order_id and @is_trustworthy are from db and cannot be set manually"""
        self.id = id
        self.order_id = order_id
        self.url = url
        self.is_trustworthy = is_trustworthy
        self.timestamp = timestamp is None and int(time.time()) or timestamp
        self.html_blob = html_blob


class ComponentResult:
    def __eq__(self, other):
        return self.__dict__ == other.__dict__

    def __init__(self, scorer_name: str, risk_score: float, score_id=None, id=None):
        """@id and @score_id is from db and cannot be set manually"""
        self.id = id
        self.score_id = score_id
        self.scorer_name = scorer_name
        self.risk_score = risk_score


class ScoreResult:
    def __eq__(self, other):
        return self.__dict__ == other.__dict__

    def __init__(self, risk_score: float, component_scores: List[ComponentResult], order_id, id=None):
        """@id is from db and cannot be set manually"""
        self.id = id
        self.order_id = order_id
        self.risk_score = risk_score
        self.component_scores = component_scores or []


class SimilarityResult:
    def __eq__(self, other):
        return self.__dict__ == other.__dict__

    def __init__(self, url_similarity: float, website_similarity: float, id2, id1=None, id=None):
        """@id is from db and cannot be set manually; @id1 and @id2 are scrape IDs from the db. Leave @id1 None if yet unknown"""
        self.id = id
        self.url_similarity = url_similarity
        self.website_similarity = website_similarity
        self.id1 = id1
        self.id2 = id2
