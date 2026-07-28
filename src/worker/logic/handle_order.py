from worker.logic.score import score_handler
from worker.logic.website_similarity.website_similarity_handler import WebsiteSimilarityHandler
from worker.logic.globals import Globals
from shared.logic.logger import LogLevel
import traceback


async def handle_order(scraper, order):
    if order is None:
        Globals.LOGGER.log_all(
            "worker/main",
            LogLevel.FAIL,
            "handle_order called without an order",
        )
        return
    Globals.LOGGER.select_order(order.id)
    Globals.LOGGER.log_all(
        "worker/main",
        LogLevel.INFO,
        f"Worker {str(Globals.WORKER_ID)} claimed order {str(order.id)} ({order.url})",
    )
    scrape_result = None
    scripts = []
    try:
        scrape_result, scripts = await scraper.scrape_url(order.url)
    except Exception:
        Globals.LOGGER.log_order(
            "worker/scraper",
            LogLevel.FAIL,
            traceback.format_exc(),
        )

    score_result = None
    similarity_results = []
    if scrape_result is not None:
        try:
            similarity_handler = WebsiteSimilarityHandler()
            similarity_results = await similarity_handler.compare_with_trusted(scrape_result)
        except Exception:
            Globals.LOGGER.log_order(
                "worker/website_similarity",
                LogLevel.FAIL,
                traceback.format_exc(),
            )

    score_result = await score_handler.create_score(
    order.url, scrape_result, scripts, str(order.id), similarity_results
    )
    score_display = "N/A"
    if score_result is not None:
        score_display = f"{score_result.risk_score}"
    Globals.LOGGER.log_all(
        "worker/main",
        LogLevel.INFO,
        f"Worker {str(Globals.WORKER_ID)} fufilled order {str(order.id)} ({order.url}) [{score_display}]",
    )
    Globals.DB.fulfil_order(order, scrape_result, score_result, similarity_results)
