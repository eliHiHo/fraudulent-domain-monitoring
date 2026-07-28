from lxml import html as lxhtml
from src.worker.logic.scraper import Scraper
import gzip


async def test_scraper(run_webserver_fixture):
    # NOTE SYNC WITH HTML FIXTURE!!
    # The public export uses a small synthetic fixture instead of a copied
    # third-party website.
    NUM_SCRIPTS_EXPECTED = 1
    NUM_IMAGES = 0

    # Dynamic scripts make fixture-based counting unreliable.
        # TEST_DIR = "/opt/fraudulent-domain-monitoring/tests/fixtures/html/synthetic/"
    # with open(TEST_DIR + "/index.html", "r") as file:
    #     HTML_EXPECTED = file.read()
    #     x = lxhtml.fromstring(HTML_EXPECTED)
    #     NUM_SCRIPTS_EXPECTED = len(
    #         [
    #             s
    #             for s in x.xpath("//script")
    #             if s.get("src") or s.text and s.text.strip() != ""
    #         ]
    #     )

    #     NUM_IMAGES = len(x.xpath("//img")) + len(x.xpath("//canvas"))

    scraper = Scraper()
    await scraper.open()

    scrape_result, scripts = await scraper.scrape_url(
        "127.0.0.1:9090"
    )
    assert scrape_result.url == "127.0.0.1:9090"
    html_scrape = gzip.decompress(scrape_result.html_blob)
    srxml = lxhtml.fromstring(html_scrape)

    # # test script extraction
    assert len(scripts) == NUM_SCRIPTS_EXPECTED

    # test image inlining
    scraped_images = srxml.xpath("//img")
    assert NUM_IMAGES == len(scraped_images)
    for i in scraped_images:
        assert "http" not in i.get("src") is not None
    assert len(srxml.xpath("//canvas")) == 0

    await scraper.close()
