"""Read-only loopback source for OBS installations without the LAN certificate."""

import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

import httpx


class Overlay(BaseHTTPRequestHandler):
    timeout = 5

    def log_message(self, *args):
        pass

    def do_GET(self):
        parts = urlsplit(self.path)
        if (
            self.headers.get("Host") != self.server.host
            or parts.netloc
            or parts.scheme
            or parts.fragment
            or ".." in self.path
        ):
            return self.send_error(403)
        if parts.path == self.server.route:
            auth = self.headers.get("Authorization", "")
            if not re.fullmatch("Bearer [a-zA-Z0-9_-]{43}", auth) or (
                parts.query and not re.fullmatch("since=[0-9]+", parts.query)
            ):
                return self.send_error(403)
        elif re.fullmatch(
            r"/(?:[A-Za-z0-9_-]+\.(?:js|css)|assets/[A-Za-z0-9_./-]+|badges/[a-f0-9]{64})?",
            parts.path,
        ):
            auth = ""
        else:
            return self.send_error(404)
        try:
            r = self.server.api.get(
                self.server.origin + self.path, headers={"Authorization": auth}
            )
        except httpx.HTTPError:
            return self.send_error(503)
        self.send_response(r.status_code)
        for key in (
            "Content-Type",
            "Cache-Control",
            "Content-Security-Policy",
            "Referrer-Policy",
            "X-Content-Type-Options",
        ):
            if key in r.headers:
                self.send_header(key, r.headers[key])
        self.send_header("Content-Length", str(len(r.content)))
        self.end_headers()
        self.wfile.write(r.content)


def start(api, port=18786):
    base = urlsplit(str(api.base_url))
    server = ThreadingHTTPServer(("127.0.0.1", port), Overlay)
    server.host = "127.0.0.1:" + str(server.server_port)
    server.origin = f"{base.scheme}://{base.netloc}"
    server.route = base.path.rstrip("/")
    server.api = api
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server
