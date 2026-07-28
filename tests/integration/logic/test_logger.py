from src.shared.logic.logger import LogLevel
from src.shared.logic.sharedglobals import SharedGlobals

def test_normal():
    SharedGlobals.LOGGER.log_levels = [LogLevel.DEBUG, LogLevel.INFO, LogLevel.FAIL]
    SharedGlobals.LOGGER.log_console("foo", LogLevel.INFO, "hello from the test")

    o = SharedGlobals.DB.create_order("foo")
    SharedGlobals.LOGGER.select_order(o.id)

    assert SharedGlobals.LOGGER.log_all("foo", LogLevel.DEBUG, "hello from the test") is not None
    SharedGlobals.LOGGER.log_order("foo", LogLevel.INFO, "hello from the test")
    assert SharedGlobals.LOGGER.log_order(
        "foo", LogLevel.WARN, "hello from the test"
    ) is not None  # invisible
    SharedGlobals.LOGGER.log_order(
        "foo", LogLevel.ERR, "hello from the test"
    )  # invisible
    assert SharedGlobals.DB.get_log(o).log.count("hello") == 2
    assert SharedGlobals.DB.get_log(o).success is True

    SharedGlobals.LOGGER.log_order("foo", LogLevel.FAIL, "intentional fail")
    assert SharedGlobals.DB.get_log(o).success is False
