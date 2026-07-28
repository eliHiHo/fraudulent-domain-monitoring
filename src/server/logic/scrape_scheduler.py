from server.logic.config import Config
from server.logic.globals import Globals
from shared.logic.logger import LogLevel
import time
import threading


class ScrapeScheduler:
    def create_scheduled_rescrape(self, name, interval, max_age, trustworthy):
        def scrape_fun():
            while True:
                Globals.LOGGER.log_console(
                    "server/scrapescheduler/" + name,
                    LogLevel.DEBUG,
                    "Checking for scheduled scrapes",
                )
                if len(Globals.DB.get_scrapes(Globals.TRUSTWORTHY_DOMAINS_LIST[0])) == 0:
                    # No scrape yet, so no age check possible
                    stale_list = Globals.TRUSTWORTHY_DOMAINS_LIST
                else:
                    stale_list = [scrape.url for scrape in Globals.DB.get_stale_scrapes(max_age=max_age, only_trustworthy=trustworthy, only_non_trustworthy=(not trustworthy))]
                if len(stale_list) != 0:
                    Globals.LOGGER.log_console(
                        "server/scrapescheduler/" + name,
                        LogLevel.INFO,
                        f"Ordering re-scrape of {len(stale_list)} domains",
                    )
                    for domain in stale_list:
                        Globals.DB.create_order(domain, is_trustworthy=True)
                else:
                    Globals.LOGGER.log_console(
                        "server/scrapescheduler/" + name,
                        LogLevel.DEBUG,
                        "No domains to scrape at this time",
                    )

                time.sleep(interval)

        threading.Thread(name=f"{name} thread", target=scrape_fun).start()

    def __init__(self):
        self.create_scheduled_rescrape("trustworthy", Config.STALE_SCRAPE_CHECK_INTERVAL_SECONDS, Config.TRUSTWORTHY_SCRAPE_MAX_AGE_SECONDS, True)
        self.create_scheduled_rescrape("non-trustworthy", Config.STALE_SCRAPE_CHECK_INTERVAL_SECONDS, Config.NON_TRUSTWORTHY_SCRAPE_MAX_AGE_SECONDS, False)
