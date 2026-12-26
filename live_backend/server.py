"""Loopback API for the project frontend."""

from http.server import ThreadingHTTPServer
from api.index import handler

if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", 8765), handler).serve_forever()
