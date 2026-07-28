from worker.logic.scraper import Scraper
from worker.logic.globals import Globals
from worker.logic.handle_order import handle_order as worker_handle_order
from unittest.mock import patch, AsyncMock

async def test_scoring(run_webserver_fixture):
    await Globals.close()
    await Globals.init()

    # create order
    Globals.DB.create_order("127.0.0.1:9090", False)

    # Process order
    scraper = Scraper()
    await scraper.open()
    ord = Globals.DB.claim_order(Globals.WORKER_ID)

    #patch to work offline
    with patch("worker.logic.score.virustotal_score.VirusTotalScore.score_url",
               new_callable=AsyncMock) as mock_vt:
        mock_vt.return_value = 0.0
        await worker_handle_order(scraper, ord)

    res = Globals.DB.get_order(ord.id)
    assert res is not None

    log = Globals.DB.get_log(res)
    assert log is not None
    assert log.success is True

    sco = Globals.DB.get_score_from_order(ord.id)
    assert sco.order_id == ord.id
    assert sco.risk_score != 0

    await Globals.close()
