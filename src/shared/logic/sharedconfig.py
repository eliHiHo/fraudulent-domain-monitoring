from shared.logic.logger import LogLevel
from typing import List


class SharedConfig:
    DB_PORT = 3306
    DB_HOST = "db"
    DB_USER = "dfs"
    DB_DATABASE = "dfs"
    DB_PASSWORD = "dfs"

    # https://radar.cloudflare.com/domains
    TRUSTWORTHY_DOMAINS_CSV = (
        "/opt/fraudulent-domain-monitoring/trustworthy-domains.csv"
    )

    LOGGER_LOG_LEVELS: List[LogLevel] = [
        LogLevel.DEBUG,
        LogLevel.INFO,
        LogLevel.WARN,
        LogLevel.ERR,
        LogLevel.FAIL,
    ]
