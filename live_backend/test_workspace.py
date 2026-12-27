import http.client
import json
import threading
import unittest
from http.server import ThreadingHTTPServer
from unittest.mock import patch

from api.index import handler


class Quiet(handler):
    def log_message(self, *args):
        pass


class WorkspaceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Quiet)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.addClassCleanup(cls.server.server_close)
        cls.addClassCleanup(cls.server.shutdown)

    def post(self, data, cookie=None, origin=None):
        headers = {"Content-Type": "application/json"}
        if cookie:
            headers["Cookie"] = cookie
        if origin:
            headers["Origin"] = origin
        conn = http.client.HTTPConnection(*self.server.server_address, timeout=5)
        try:
            conn.request(
                "POST", "/api/index", body=json.dumps(data).encode(), headers=headers
            )
            res = conn.getresponse()
            return res.status, json.load(res), res.getheader("Set-Cookie")
        finally:
            conn.close()

    @patch("api.index.work", return_value={"items": []})
    def test_no_cookie_cannot_write(self, store):
        for app in ("jobs",):
            for action in ("create", "update", "delete", "restore"):
                for cookie in (None, "__Host-workspace=invalid"):
                    status, _, new = self.post(dict(app=app, action=action), cookie)
                    self.assertEqual(status, 428)
                    self.assertIsNone(new)
        store.assert_not_called()

    @patch("api.index.work", return_value={"items": []})
    def test_browser_must_return_issued_cookie(self, store):
        first, body, header = self.post(dict(app="jobs", action="list"))
        self.assertEqual(first, 200)
        self.assertTrue(body["verify_cookie"])
        self.assertIn("HttpOnly", header)
        self.assertIn("Secure", header)
        self.assertIn("SameSite=Strict", header)
        status, body, _ = self.post(
            dict(app="jobs", action="list"), header.split(";")[0]
        )
        self.assertEqual(status, 200)
        self.assertFalse(body.get("verify_cookie"))
        self.assertEqual(store.call_args.args[1], header.split(";")[0].split("=")[1])

    @patch("api.index.work")
    def test_queue_rejects_cross_origin(self, store):
        status, _, _ = self.post(
            dict(app="jobs", action="list"), origin="https://example.org"
        )
        self.assertEqual(status, 403)
        store.assert_not_called()

    def test_stateless_analysis_needs_no_cookie(self):
        status, result, cookie = self.post(
            dict(app="jobs", skills="SQL", description="SQL developer")
        )
        self.assertEqual((status, result["coverage"], cookie), (200, 100, None))
