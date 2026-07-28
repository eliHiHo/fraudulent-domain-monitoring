import pytest
from worker.logic.globals import Globals
from worker.logic.score.domain_score import DomainScore


class _FakeTrustworthyDomains:
    # facebook (len 8) enables the similarity-fallback guards (Y12*) which are
    # unreachable with only labels of length < 8.
    # linkedin (len 8) is the second long label for cross-validating length pruning.
    # walmart (has 'w') enables the vv->w multi-char confusable positive path;
    # no other trusted label in this list has 'w', 'm' from 'rn', or 'd' from 'cl'.
    domains_list = [
        "google.com",
        "paypal.com",
        "amazon.com",
        "microsoft.com",
        "apple.com",
        "facebook.com",
        "linkedin.com",
        "walmart.com",
    ]


@pytest.fixture
def scorer(monkeypatch):
    monkeypatch.setattr(Globals, "TRUSTWORTHY_DOMAINS", _FakeTrustworthyDomains())
    return DomainScore()
