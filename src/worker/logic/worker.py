from worker.logic.globals import Globals
from shared.logic.logger import LogLevel
from worker.logic.scraper import Scraper
from worker.logic.handle_order import handle_order
import asyncio
import time


async def run():
    await Globals.init()
    scraper = Scraper()
    await scraper.open()
    Globals.LOGGER.log_console(
        "worker/main",
        LogLevel.INFO,
        "Worker " + str(Globals.WORKER_ID) + " initialized",
    )

    while Globals.SIGHANDLER.run:
        order = Globals.DB.claim_order(Globals.WORKER_ID)
        if order is not None:
            await handle_order(scraper, order)
        else:
            time.sleep(10)

    await scraper.close()
    await Globals.close()

    Globals.LOGGER.log_console(
        "worker/main",
        LogLevel.INFO,
        "Worker " + str(Globals.WORKER_ID) + " exiting",
    )


# NOTE: Don't import this file into tests. This will run and cause a hang at "Collecting..."
asyncio.run(run())
