from shared.logic.sharedconfig import SharedConfig


class Config(SharedConfig):
    WEB_SERVER_PORT = 8080
    WEB_SERVER_LISTEN_ADDRESS = "0.0.0.0"

    STALE_SCRAPE_CHECK_INTERVAL_SECONDS = 24 * 60 * 60  # once a day
    TRUSTWORTHY_SCRAPE_MAX_AGE_SECONDS = 20 * 24 * 60 * 60  # a little less than a month
    NON_TRUSTWORTHY_SCRAPE_MAX_AGE_SECONDS = 30 * 24 * 60 * 60  # a month
