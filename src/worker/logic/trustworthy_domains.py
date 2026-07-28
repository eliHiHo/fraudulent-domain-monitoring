from worker.logic.globals import Globals
from worker.logic.config import Config
from multiprocessing import Pool
from typing import List, Any
from shared.logic.logger import LogLevel


class TrustworthyDomains:
    def __init__(self):
        with open(Config.TRUSTWORTHY_DOMAINS_CSV) as f:
            next(f)  # "domain"
            self.domains_list = [line.strip() for line in f]

        Globals.LOGGER.log_console(
            "worker/main",
            LogLevel.INFO,
            f"Found {len(self.domains_list)} trustworthy domains",
        )

    def parallel_foreach(self, fun) -> List[Any]:
        results = None
        with Pool() as pool:
            results = pool.map(fun, self.domains_list)
        return [r for r in results if r is not None]
