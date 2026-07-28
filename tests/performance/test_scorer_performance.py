import pytest
import asyncio
import time
import tracemalloc
import gc
from shared.persistence.adapter import ScrapeResult, SimilarityResult
from worker.logic.score import score_handler
from worker.logic.globals import Globals


@pytest.mark.asyncio
async def test_scoring_stress_and_throughput(file_logger):
    """Simuliert massive, gleichzeitige CPU-Last auf den score_handler."""
    heavy_html = "<html>" + "<div> Fake Login Form Action Critical Secure </div>" * 1000 + "</html>"

    heavy_scripts = [
        f"function suspicious_eval_wrapper_{i}() {{ return eval('atob(\"Y29uc29sZS5sb2coMSk=\")'); }}"
        for i in range(100)
    ]

    mock_similarities = [
        SimilarityResult(url_similarity=95.2, website_similarity=88.7, id2=i, id1=100 + i)
        for i in range(20)
    ]

    scrape_result = ScrapeResult(
        url="http://heavy-phishing-target-domain.com",
        html_blob=heavy_html
    )

    CONCURRENT_REQUESTS = 200
    results = []

    t0 = time.time()
    tracemalloc.start()

    # 1. Warmup & Start-Messung
    warmup_tasks = [
        score_handler.create_score(
            domain="...", scrape=scrape_result, scripts=heavy_scripts, order_id=Globals.DB.create_order(i).id, similarity_results=mock_similarities
        ) for i in range(50)
    ]
    await asyncio.gather(*warmup_tasks)

    gc.collect()  # Garbage Collector aufräumen lassen
    start_mem, _ = tracemalloc.get_traced_memory()

    # 2. Eigentlicher Last-Durchlauf (5 Wellen à 40 Requests = 200 Requests)
    for _ in range(5):
        tasks = [
            score_handler.create_score(
                domain="...", scrape=scrape_result, scripts=heavy_scripts, order_id=Globals.DB.create_order(i).id, similarity_results=mock_similarities
            ) for i in range(60, 100)
        ]
        wave_results = await asyncio.gather(*tasks)
        results.extend(wave_results)

    gc.collect()
    end_mem, _ = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    total_duration = time.time() - t0
    ram_usage_mb = (end_mem - start_mem) / (1024 * 1024)
    throughput = CONCURRENT_REQUESTS / total_duration
    avg_latency_ms = (total_duration / CONCURRENT_REQUESTS) * 1000

    # Report schreiben
    file_logger.info("=" * 45)
    file_logger.info("SCORER STRESS TEST REPORT")
    file_logger.info("-" * 45)
    file_logger.info(f"Gleichzeitige Requests: {CONCURRENT_REQUESTS}")
    file_logger.info(f"Gesamtdauer:            {total_duration:.2f} Sekunden")
    file_logger.info(f"Durchsatz:              {throughput:.2f} Scores/Sekunde")
    file_logger.info(f"Mittlere Latenz:        {avg_latency_ms:.2f} ms")
    file_logger.info(f"Zusätzlicher RAM:       {ram_usage_mb:.2f} MB")
    file_logger.info("=" * 45)

    assert ram_usage_mb < 50.0  # Schwellenwert für Memory Leaks
    assert len(results) == CONCURRENT_REQUESTS

    if avg_latency_ms >= 600.0:
        file_logger.error(f"Bottleneck im Scorer! Latenz zu hoch: {avg_latency_ms:.2f}ms")

    assert avg_latency_ms < 600.0
    for res in results:
        assert res is not None
        assert 0 <= res.risk_score <= 100
