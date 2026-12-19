"""A small HTTP server on this machine."""

import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer


class Answers(BaseHTTPRequestHandler):
    """Answer by the last part of the path."""

    def do_GET(self) -> None:  # pylint: disable=invalid-name
        """Send a small, missing, broken, or endless reply."""
        status = {"missing": 404, "broken": 500}.get(self.path.split("/")[-1].split("?")[0], 200)
        body = self.path.encode() if "huge" not in self.path else b"x" * (9 * 1024 * 1024)
        self.send_response(status)
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body)
        except ConnectionError:
            self.close_connection = True

    def log_message(self, format: str, *args: object) -> None:
        """Stay quiet."""


def serve() -> Iterator[str]:
    """Address of a server on this machine."""
    server = HTTPServer(("127.0.0.1", 0), Answers)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}/"
    server.shutdown()
    server.server_close()
