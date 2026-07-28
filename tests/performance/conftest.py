import pytest
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import socketserver
import threading
import os
import logging
from worker.logic.scraper import Scraper


@pytest.fixture(scope="session", autouse=True)
def file_logger():
    """Initialisiert den Datei-Logger für die gesamte Test-Session."""
    log_file = "test_performance_results.log"

    # create logger
    perflog = logging.getLogger('PerfTests"')
    perflog.setLevel(logging.INFO)

    #create file handler
    fh = logging.FileHandler(log_file)
    fh.setLevel(logging.INFO)

    # create formatter
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')

    # add formatter to fh
    fh.setFormatter(formatter)

    # add fh to logger
    perflog.addHandler(fh)


    with open(log_file, "a") as f:
        f.write("\n" + "=" * 50 + "\n NEW TEST SESSION STARTED \n" + "=" * 50 + "\n")

    return perflog




@pytest.fixture
async def setup_scraper():
    scraper = Scraper()
    await scraper.open()
    yield scraper
    await scraper.close()

def pytest_collection_modifyitems(items):
    for item in items:
        item.add_marker(pytest.mark.performance)
