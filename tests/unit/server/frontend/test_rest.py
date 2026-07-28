from typing import List

from server.frontend.rest import RESTServer
from server.logic.globals import Globals
from server.logic.config import Config
from shared.persistence.objects import Order, ScrapeResult, ScoreResult, ComponentResult
from threading import Thread
from shared.logic.logger import LogLevel
import requests


def test_rest():
    Globals.init()
    rh = RESTServer()
    thread = Thread(target=rh.serve)
    thread.start()

    basepath = f"http://127.0.0.1:{Config.WEB_SERVER_PORT}/"
    submitpath = basepath + "submit"
    statuspath = basepath + "order_status"

    # no order set
    assert requests.get(statuspath).status_code == 404

    # order unclaimed
    o: Order = Globals.DB.create_order("test", False)
    assert requests.get(f"{statuspath}/{o.id}").status_code == 202

    # order claimed
    o = Globals.DB.claim_order(123)
    assert requests.get(f"{statuspath}/{o.id}").status_code == 102

    # order fulfilled
    Globals.DB.fulfil_order(
        o,
        ScrapeResult(o.url, "foo"),
        ScoreResult(6.9, [ComponentResult("test", 0.5)], o.id),
        [],
    )
    assert requests.get(f"{statuspath}/{o.id}").status_code == 201

    # error during processing
    o: Order = Globals.DB.create_order("test_fail", False)
    o = Globals.DB.claim_order(123)
    Globals.LOGGER.select_order(o.id)
    Globals.LOGGER.log_order("test_fail", LogLevel.FAIL, "fail_test")
    assert requests.get(f"{statuspath}/{o.id}").status_code == 500

    # test trustworthy behaviour
    assert not Globals.DB.get_order(int(requests.post(url=submitpath, headers={"Content-Type": "text/plain"}, data="nottrustworthyok")
                                        .headers.get("Location").split("/")[-1])).is_trustworthy
    assert Globals.DB.get_order(int(requests.post(url=submitpath, headers={"Content-Type": "text/plain"}, data=Globals.TRUSTWORTHY_DOMAINS_LIST[0])
                                        .headers.get("Location").split("/")[-1])).is_trustworthy

    rh.stop()
    thread.join()
    Globals.close()
