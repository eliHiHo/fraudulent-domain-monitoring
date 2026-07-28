from shared.persistence.db.mariadb import MariaDB
from shared.persistence.adapter import DBAdapter
from shared.logic.logger import Logger
from shared.logic.sharedconfig import SharedConfig
from typing import List
import os

class SharedGlobals:
    DB: DBAdapter = None
    TRUSTWORTHY_DOMAINS: List[str] = None
    LOGGER: Logger = None

    @staticmethod
    def init():
        SharedGlobals.DB = MariaDB(os.environ["TYPE"] == "SERVER")
        SharedGlobals.LOGGER = Logger(SharedGlobals.DB, SharedConfig.LOGGER_LOG_LEVELS)

    @staticmethod
    def close():
        SharedGlobals.DB.close()
