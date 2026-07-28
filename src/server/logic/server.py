from server.logic.globals import Globals
from server.logic.scrape_scheduler import ScrapeScheduler
from server.frontend.rest import RESTServer
from shared.logic.logger import LogLevel

print("Server starting")

Globals.init()

Globals.LOGGER.log_console(
    "server/main",
    LogLevel.INFO,
    "Server is up",
)

ScrapeScheduler()
RESTServer().serve()  # blocking

Globals.close()

print("Server exiting")
