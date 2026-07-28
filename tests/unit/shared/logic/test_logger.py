from src.shared.logic.logger import LogLevel
from src.shared.logic.sharedglobals import SharedGlobals
import pytest


def test_nones():
    try:
        SharedGlobals.LOGGER.select_order(None)
        pytest.xfail("None order was selected")
    except:
        pass

    try:
        SharedGlobals.LOGGER.log_console(None, LogLevel.INFO, "foo")
        pytest.xfail("none component possible")
    except:
        pass

    try:
        SharedGlobals.LOGGER.log_console("foo", None, "foo")
        pytest.xfail("invalid loglevel possible")
    except:
        pass

    try:
        SharedGlobals.LOGGER.log_console("foo", LogLevel.INFO, None)
        pytest.xfail("none content possible")
    except:
        pass
