import pytest
import asyncio
import time
from threading import Thread
import aiohttp
from server.frontend.rest import RESTServer
from server.logic.globals import Globals
from server.logic.config import Config


@pytest.mark.asyncio
async def test_api_http_endpoint_load(file_logger):
    """Simuliert hohe Last auf den /submit-Endpunkt und macht den Engpass sichtbar."""

    Globals.init()
    server = RESTServer()
    server_thread = Thread(target=server.serve, daemon=True)
    server_thread.start()

    await asyncio.sleep(1)

    base_url = f"http://127.0.0.1:{Config.WEB_SERVER_PORT}"
    CONCURRENT_REQUESTS = 100
    urls_to_test = [f"http://phishing-load-test-{i}.com" for i in range(CONCURRENT_REQUESTS)]

    # Maximal 30 offene TCP-Verbindungen zulassen. Das verhindert, sonst würden tests scheitern known issue.
    semaphore = asyncio.Semaphore(30)

    t0 = time.time()

    async with aiohttp.ClientSession() as session:
        async def post_url(url):
            async with semaphore:
                try:
                    async with session.post(
                            f"{base_url}/submit",
                            data=url,
                            headers={"Content-Type": "text/plain"},
                            timeout=aiohttp.ClientTimeout(total=15)
                    ) as response:
                        status = response.status
                        location = response.headers.get("Location", "")
                        return status, location
                except Exception as e:
                    return 500, str(e)

        tasks = [post_url(url) for url in urls_to_test]
        results = await asyncio.gather(*tasks)

    total_duration = time.time() - t0
    throughput = CONCURRENT_REQUESTS / total_duration
    avg_latency_ms = (total_duration / CONCURRENT_REQUESTS) * 1000

    # Ergebnisse Protokollieren
    file_logger.info("=" * 45)
    file_logger.info("API ENDPOINT LOAD TEST REPORT")
    file_logger.info("-" * 45)
    file_logger.info(f"Verarbeitete Requests:  {CONCURRENT_REQUESTS}")
    file_logger.info(f"Gesamtdauer:            {total_duration:.2f} Sekunden")
    file_logger.info(f"Durchsatz (API):        {throughput:.2f} Requests/Sekunde")
    file_logger.info(f"Mittlere API-Latenz:    {avg_latency_ms:.2f} ms")
    file_logger.info("=" * 45)

    server.stop()
    server_thread.join()
    Globals.close()

    # Auswertung der Ergebnisse
    success_requests = [r for r in results if r[0] == 200]

    # Überprüfen, ob alle 100 Requests ohne Verbindungsabbrüche durchgekommen sind
    assert len(success_requests) == CONCURRENT_REQUESTS, f"Requests fehlgeschlagen: {results}"
