from src.shared.persistence.objects import (
    Order,
    # SimilarityResult,
    ScrapeResult,
    ScoreResult,
    ComponentResult,
)
import time
from src.shared.logic.sharedglobals import SharedGlobals
import pytest


def test_empty():
    mdb = SharedGlobals.DB
    assert len(mdb.get_orders()) == 0
    assert mdb.claim_order(123) is None
    assert mdb.get_order(123) is None
    assert mdb.get_log(None) is None
    assert mdb.get_scrape(123) is None
    assert mdb.get_scrapes("foo") == []
    assert mdb.get_scrape_from_order(123) is None


def test_db():
    mdb = SharedGlobals.DB

    # Order Creation
    mdb.create_order("foo")
    assert mdb.get_orders()[0] == Order("foo", False, -1, False, mdb.get_orders()[0].id)
    o1 = mdb.claim_order(123)
    assert o1 is not None
    assert mdb.get_orders()[0] == Order("foo", False, 123, False, mdb.get_orders()[0].id)

    mdb.create_order("bar")
    assert mdb.get_orders()[1] == Order("bar", False, -1, False, mdb.get_orders()[1].id)
    o2 = mdb.claim_order(456)
    assert o2 is not None
    assert mdb.get_orders()[1] == Order("bar", False, 456, False, mdb.get_orders()[1].id)

    # duplicate order
    mdb.create_order("bar")
    assert mdb.claim_order(678) is None

    mdb.create_order("baz")
    o3 = mdb.claim_order(678)

    assert len(mdb.get_orders()) == 3

    # Order fulilments
    mdb.fulfil_order(
        o1,
        ScrapeResult(o1.url, "foo"),
        ScoreResult(50, [ComponentResult("test1", 25), ComponentResult("test2", 75)], o1.id),
        [],
    )
    assert mdb.get_orders()[0] == Order("foo", False, 123, True, mdb.get_orders()[0].id)

    mdb.fulfil_order(
        o2,
        ScrapeResult(o2.url, "bar"),
        ScoreResult(50, [ComponentResult("test1", 25), ComponentResult("test2", 75)], o2.id),
        [],
    )
    assert mdb.get_orders()[1] == Order("bar", False, 456, True, mdb.get_orders()[1].id)

    mdb.fulfil_order(
        o3,
        ScrapeResult(o3.url, "baz"),
        ScoreResult(50, [ComponentResult("test", 50)], o3.id),
        [],
    )

    # repeated order fulfilment
    try:
        mdb.fulfil_order(
            o3,
            ScrapeResult(o3.url, "baz"),
            ScoreResult(50, [ComponentResult("test1", 25), ComponentResult("test2", 75)], o3.id),
            [],
        )
        pytest.xfail("repeated order fulfilment possible")
    except:
        pass

    # get_scrapes
    assert len(mdb.get_scrapes("bar")) == 1
    assert mdb.get_scrapes("bar")[0].url == "bar"
    assert mdb.get_scrapes("bar")[0].html_blob == b"bar"
    assert mdb.get_scrape_from_order(o3.id).url == "baz"

    # get_score
    score1 = mdb.get_score_from_order(o1.id)
    assert score1 is not None
    assert score1.risk_score == 50
    assert len(score1.component_scores) == 2
    assert score1.component_scores[0].scorer_name == "test1"
    assert score1.component_scores[0].risk_score == 25
    assert score1.component_scores[1].scorer_name == "test2"
    assert score1.component_scores[1].risk_score == 75

def test_recent_scrapes():
    mdb = SharedGlobals.DB

    def create_dummy_scrape(name, worker_id, is_trustworthy):
        mdb.create_order(name, is_trustworthy=is_trustworthy)
        o = mdb.claim_order(worker_id)
        mdb.fulfil_order(
            o,
            ScrapeResult(o.url, name),
            ScoreResult(50, [ComponentResult(name, 25), ComponentResult(name, 75)], o.id),
            [],
        )
        time.sleep(1)

    create_dummy_scrape("non-trustworthy", 1, False)
    assert len(mdb.get_recent_trustworthy_scrapes()) == 0
    assert len(mdb.get_stale_scrapes(0, only_trustworthy=False, only_non_trustworthy=False)) == 1
    assert len(mdb.get_stale_scrapes(0, only_trustworthy=False, only_non_trustworthy=True)) == 1
    assert mdb.get_stale_scrapes(0, only_trustworthy=False, only_non_trustworthy=False)[0].url == "non-trustworthy"
    assert mdb.get_stale_scrapes(0, only_trustworthy=False, only_non_trustworthy=True)[0].url == "non-trustworthy"

    create_dummy_scrape("trustworthy", 1, True)
    assert len(mdb.get_recent_trustworthy_scrapes()) == 1
    assert len(mdb.get_stale_scrapes(0, only_trustworthy=False, only_non_trustworthy=False)) == 2
    assert len(mdb.get_stale_scrapes(0, only_trustworthy=False, only_non_trustworthy=True)) == 1
    assert mdb.get_stale_scrapes(0, only_trustworthy=False, only_non_trustworthy=False)[0].url == "non-trustworthy"
    assert mdb.get_stale_scrapes(0, only_trustworthy=False, only_non_trustworthy=False)[1].url == "trustworthy"
    assert mdb.get_stale_scrapes(0, only_trustworthy=True, only_non_trustworthy=False)[0].url == "trustworthy"

    assert len(mdb.get_stale_scrapes(10, only_trustworthy=False, only_non_trustworthy=False)) == 0
