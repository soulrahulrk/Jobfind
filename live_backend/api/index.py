from http.server import BaseHTTPRequestHandler
from http.cookies import SimpleCookie
import json
import re
import secrets
import sys
from urllib.parse import urlsplit

from core.analysis import WORKFLOWS
from core.store import work, Conflict, STATES


class handler(BaseHTTPRequestHandler):
    def send(self, status, data, token=None):
        body = json.dumps(data, allow_nan=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "private, no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if token:
            self.send_header(
                "Set-Cookie",
                "__Host-workspace="
                + token
                + "; Max-Age=7776000; Path=/; Secure; HttpOnly; SameSite=Strict",
            )
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self.send(200, dict(service="rahul-live-tools", version=1))

    def do_POST(self):
        try:
            origin = self.headers.get("Origin")
            if origin and urlsplit(origin).netloc != self.headers.get("Host"):
                return self.send(
                    403, {"error": "Use this tool from its original site."}
                )
            if self.headers.get_content_type() != "application/json":
                return self.send(415, {"error": "Use JSON."})
            size = int(self.headers.get("Content-Length", "0"))
            if not 1 <= size <= 500000:
                return self.send(413, {"error": "Send up to 500 KB."})
            data = json.loads(self.rfile.read(size))
            if not isinstance(data, dict) or not isinstance(data.get("app"), str):
                raise ValueError("Provide a valid app name.")
            if data["app"] != "jobs":
                raise ValueError("Unknown app.")
            if "action" in data:
                cookie = SimpleCookie(self.headers.get("Cookie", "")).get(
                    "__Host-workspace"
                )
                if data["app"] not in STATES or data["action"] not in (
                    "list",
                    "create",
                    "update",
                    "restore",
                    "delete",
                ):
                    raise ValueError("Unknown queue action.")
                if not cookie or not re.fullmatch("[a-f0-9]{64}", cookie.value):
                    if (
                        data["action"] != "list"
                        or "cursor" in data
                        or data.get("require_workspace")
                    ):
                        return self.send(
                            428,
                            {
                                "error": "Queue cookie missing. Enable cookies and refresh the queue before saving."
                            },
                        )
                    # A client must return the token before the first write. A
                    # browser rejecting cookies cannot recover an unowned row.
                    return self.send(
                        200, {"items": [], "verify_cookie": True}, secrets.token_hex(32)
                    )
                return self.send(200, work(data, cookie.value), cookie.value)
            fn = WORKFLOWS.get(data["app"])
            if not fn:
                raise ValueError("Unknown app or missing queue action.")
            self.send(200, fn(data))
        except Conflict:
            self.send(
                409,
                {
                    "error": "This item changed or is no longer available. Refresh and try again."
                },
            )
        except (json.JSONDecodeError, UnicodeError, RecursionError):
            self.send(400, {"error": "Check the JSON format."})
        except ValueError as err:
            self.send(422, {"error": str(err)})
        except Exception as err:
            print("Workflow failed:", type(err).__name__, file=sys.stderr)
            self.send(503, {"error": "The service is unavailable. Please try again."})
