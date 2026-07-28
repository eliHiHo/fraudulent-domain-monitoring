from shared.logic.sharedconfig import SharedConfig

class Config(SharedConfig):
    SCRAPER_FETCH_TIMEOUT_MS = 10_000

    # output before weighing (0..1)
    OUTPUT_SCORER_ERROR       = 0.2

    # Relative scorer weights for final risk score aggregation.
    # Values are relative – they don't have to sum to 1.0.
    # Individual outputs are multiplied with weights and capped to 100
    WEIGHT_JSENTROPY          = 10
    WEIGHT_DOMAIN_SCORE       = 30
    WEIGHT_WEBSITE_SIMILARITY = 50
    WEIGHT_VIRUSTOTAL         = 60
