"""Run with python -m unittest test_backend from live_backend."""

import unittest
from core.analysis import WORKFLOWS
from core.store import work
from unittest.mock import patch, MagicMock
import io


class Backend(unittest.TestCase):
    def test_example(self):
        result = WORKFLOWS["jobs"](
            {
                "app": "jobs",
                "skills": "Python, SQL",
                "description": "Python graduate developer",
            }
        )
        for key, value in {"coverage": 50}.items():
            self.assertEqual(result[key], value)

    def test_empty(self):
        with self.assertRaises(ValueError):
            WORKFLOWS["jobs"]({})

    @patch.dict(
        "os.environ",
        SUPABASE_URL="https://example.invalid",
        SUPABASE_PUBLISHABLE_KEY="test",
    )
    @patch("core.store.urlopen")
    def test_list(self, remote):
        resp = MagicMock()
        resp.__enter__.return_value = io.BytesIO(b"[]")
        remote.return_value = resp
        self.assertEqual(
            work({"app": "jobs", "action": "list"}, "f" * 64), {"items": []}
        )
        self.assertIn("app=eq.jobs", remote.call_args.args[0].full_url)

    def test_reject_empty_title(self):
        with self.assertRaises(ValueError):
            work({"app": "jobs", "action": "create", "title": " "}, "f" * 64)
