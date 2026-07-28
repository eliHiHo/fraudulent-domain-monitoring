from http.server import HTTPServer, SimpleHTTPRequestHandler
import threading
import pytest

TEST_DIR = "/opt/fraudulent-domain-monitoring/tests/fixtures/html/synthetic/"


class CustomRequestHandler(SimpleHTTPRequestHandler):
    # https://stackoverflow.com/a/52531444
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=TEST_DIR, **kwargs)

    # https://stackoverflow.com/a/53866288
    def send_response(self, *args, **kwargs):
        SimpleHTTPRequestHandler.send_response(self, *args, **kwargs)
        self.send_header("Access-Control-Allow-Origin", "http://127.0.0.1:9090")


@pytest.fixture
def run_webserver_fixture(request):
    server = HTTPServer(("127.0.0.1", 9090), CustomRequestHandler)
    thread = threading.Thread(target=server.serve_forever)
    thread.start()

    yield "http://127.0.0.1:9090"

    server.shutdown()
    server.server_close()
    thread.join()
