import pytest
from src.shared.logic.sharedglobals import SharedGlobals
from src.worker.logic.globals import Globals as WGlobals
from src.server.logic.globals import Globals as SGlobals
import os

pytest_plugins = ["tests.fixtures.html.web_server_fixture"]


@pytest.fixture(autouse=True)
async def handle_globals():
    os.environ["TYPE"] = "SERVER" # allow DB initialisation
    # https://stackoverflow.com/a/22638709
    SharedGlobals.init()
    await WGlobals.init()
    SGlobals.init()

    yield  # Run test

    SharedGlobals.DB.wipe_db()
    SharedGlobals.close()
    await WGlobals.close()
    SGlobals.close()
