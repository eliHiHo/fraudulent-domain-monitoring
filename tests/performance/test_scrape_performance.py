import time
import pytest
import asyncio


@pytest.mark.asyncio
async def test_high_load_scraping(setup_scraper,  run_webserver_fixture, file_logger):
    scraper = setup_scraper
    test_page =  run_webserver_fixture

    # 100 Requests simulieren
    urls_to_test = [test_page for _ in range(100)]

    start_time = time.time()

    tasks = [scraper.scrape_url(url) for url in urls_to_test]
    results = await asyncio.gather(*tasks)

    total_duration = time.time() - start_time
    avg_latency_ms = (total_duration / len(urls_to_test)) * 1000

    file_logger.info("=" * 45)
    file_logger.info("SCRAPER PERFORMANCE REPORT")
    file_logger.info("-" * 45)
    file_logger.info(f"Verarbeitete URLs:      {len(urls_to_test)}")
    file_logger.info(f"Gesamtdauer:            {total_duration:.2f} Sekunden")
    file_logger.info(f"Durchsatz:              {len(urls_to_test) / total_duration:.2f} Scrapes/Sekunde")
    file_logger.info(f"Mittlere Latenz:        {avg_latency_ms:.2f} ms")
    file_logger.info("=" * 45)

    for result, _ in results:
        assert result is not None

    if avg_latency_ms >= 500.0:
        file_logger.error(f"Bottleneck im Scraper! Latenz zu hoch: {avg_latency_ms:.2f}ms")
    assert avg_latency_ms < 500.0
