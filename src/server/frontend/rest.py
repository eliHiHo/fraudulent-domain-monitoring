from http.server import HTTPServer, SimpleHTTPRequestHandler
from server.logic.globals import Globals
from shared.logic.logger import LogLevel
from server.logic.config import Config


class RESTHandler(SimpleHTTPRequestHandler):
    def do_POST(self):
        if self.path == "/submit":
            content_length = int(self.headers.get("Content-Length", 0))
            domain = self.rfile.read(content_length).decode("utf-8")

            oid = Globals.DB.create_order(domain, domain in Globals.TRUSTWORTHY_DOMAINS_LIST).id
            Globals.LOGGER.select_order(oid)
            Globals.LOGGER.log_all(
                "server/frontend/REST",
                LogLevel.INFO,
                "Order received: " + domain,
            )

            self.send_response(200)
            self.send_header("Location", f"/order_status/{oid}")
            self.end_headers()
        else:
            self.send_response(404)

    def do_GET(self):
        if self.path.startswith("/order_status/"):
            id = int(self.path.removeprefix("/order_status/"))
            Globals.LOGGER.log_console(
                "server/frontend/REST",
                LogLevel.DEBUG,
                "Order status request for: " + str(id),
            )
            scr = Globals.DB.get_scrape_from_order(id)
            ord = Globals.DB.get_order(id)
            log = Globals.DB.get_log(ord)

            if log is not None and log.success is False:
                self.send_response(500)  # error during processing
            elif scr is None and ord is None:
                self.send_response(404)  # invalid
            elif scr is None and ord.worker_id == -1:
                self.send_response(202)  # unclaimed
            elif scr is None and ord.worker_id != -1:
                self.send_response(102)  # processing
            elif log is not None and log.success is True:
                self.send_response(201)  # processed
            else:
                Globals.LOGGER.log_console(
                    "server/frontend/REST",
                    LogLevel.ERR,
                    f"Order status request state not implmemented (log type {type(log)}) (scrape type {type(scr)}) (order type {type(ord)}) (log status {log.success}) (worker id {ord.worker_id})",
                )

            self.send_header("Content-Length", "0")
            self.end_headers()
        elif self.path == "/help":
            html_content = f"""
                <!DOCTYPE html>
                <html lang="en">
                <head>
                    <meta charset="UTF-8">
                    <title>Info</title>
                </head>
                <body>
                    <h1>Curl Usage</h1>
                    <ul>
                        <li><code>curl --header "Content-Type: text/plain" --request POST --data '[domain]' -v http://{Config.WEB_SERVER_LISTEN_ADDRESS}:{Config.WEB_SERVER_PORT}/submit</code></li>
                        <li><code>curl -v http://{Config.WEB_SERVER_LISTEN_ADDRESS}:{Config.WEB_SERVER_PORT}/order_status/[id]</code></li>
                    </ul>
                    <h1>Reponse codes</h1>
                    <ul>
                        <li><code>404</code>: Not Found</li>
                        <li><code>202</code>: Not claimed</li>
                        <li><code>102</code>: Processing</li>
                        <li><code>201</code>: Processed</li>
                    </ul>
                </body>
                </html>
            """
            self.send_response(200)  # Status code
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html_content.encode("utf-8"))))
            self.end_headers()
            self.wfile.write(bytes(html_content, "utf-8"))
        else:
            self.send_response(404)
            self.end_headers()


class RESTServer:
    def __init__(self):
        self.httpd = HTTPServer(
            (Config.WEB_SERVER_LISTEN_ADDRESS, Config.WEB_SERVER_PORT), RESTHandler
        )

    def serve(self):
        Globals.LOGGER.log_console(
            "server/frontend/REST",
            LogLevel.INFO,
            f"Serving on {Config.WEB_SERVER_LISTEN_ADDRESS}:{Config.WEB_SERVER_PORT}",
        )
        self.httpd.serve_forever()

    def stop(self):
        Globals.LOGGER.log_console(
            "server/frontend/REST",
            LogLevel.INFO,
            f"Stopping",
        )
        self.httpd.shutdown()
        self.httpd.server_close()
