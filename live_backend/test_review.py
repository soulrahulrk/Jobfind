import unittest
import io, json, os
from unittest.mock import patch
from core.store import work, Conflict, PAGE_SIZE
from core.analysis import jobs


@patch.dict(
    os.environ, SUPABASE_URL="https://example.invalid", SUPABASE_PUBLISHABLE_KEY="test"
)
class QueueReview(unittest.TestCase):
    def setUp(self):
        self.token = "a" * 64
        self.row = dict(
            id="10000000-0000-0000-0000-000000000001",
            updated_at="2026-10-01T08:14:32.456+00:00",
        )

    @patch("core.store.urlopen")
    def test_lost_response_retries_only_reads(self, remote):
        remote.side_effect = [
            ConnectionResetError(),
            io.BytesIO(b"[]"),
            ConnectionResetError(),
        ]
        self.assertEqual(
            work(dict(app="jobs", action="list"), self.token), {"items": []}
        )
        with self.assertRaises(RuntimeError):
            work(dict(app="jobs", action="create", title="test"), self.token)
        self.assertEqual(remote.call_count, 3)

    @patch("core.store.urlopen")
    def test_page_cursor_and_tied_timestamps(self, remote):
        remote.side_effect = [
            io.BytesIO(json.dumps([self.row] * (PAGE_SIZE + 1)).encode()),
            io.BytesIO(b"[]"),
        ]
        data = dict(app="jobs", action="list")
        result = work(data, self.token)
        self.assertEqual(len(result["items"]), PAGE_SIZE)
        work(dict(data, cursor=result["next_cursor"]), self.token)
        url = remote.call_args.args[0].full_url
        self.assertIn("updated_at.desc,id.desc", url)
        self.assertIn("id.lt." + self.row["id"], url)
        self.assertIn("%2B00%3A00", url)

    @patch("core.store.urlopen")
    def test_restore_rejects_entire_bad_batch(self, remote):
        for records in (
            [],
            [{"title": "ok"}, {"title": "   "}],
            [{"title": "ok"}] * 26,
            [{"title": "test", "state": "Applied"}],
        ):
            with self.assertRaises(ValueError):
                work(dict(app="deskly", action="restore", records=records), self.token)
        remote.assert_not_called()

    @patch("core.store.urlopen")
    def test_restore_inserts_only_editable_fields(self, remote):
        remote.return_value = io.BytesIO(b'[{"revision":1}]')
        item = dict(self.row, app="jobs", revision=2, owner_key="ignore", title="Test")
        work(dict(app="deskly", action="restore", records=[item]), self.token)
        payload = json.loads(remote.call_args.args[0].data)
        self.assertEqual(
            payload,
            [
                dict(
                    title="Test",
                    app="deskly",
                    state="Open",
                    priority="Medium",
                    notes="",
                )
            ],
        )

    @patch("core.store.urlopen")
    def test_invalid_id_and_stale_edit(self, remote):
        data = dict(app="deskly", title="Item", action="update", revision=2)
        with self.assertRaises(ValueError):
            work(dict(data, id="-" * 36), self.token)
        remote.assert_not_called()
        remote.return_value = io.BytesIO(b"[]")
        with self.assertRaises(Conflict):
            work(dict(data, id=self.row["id"]), self.token)
        self.assertIn("revision=eq.2", remote.call_args.args[0].full_url)


class SkillTests(unittest.TestCase):
    def test_aliases_and_language_boundaries(self):
        result = jobs(
            {
                "skills": "C, Java, JS, JavaScript, Node.js, ML, C#",
                "description": "C++ with JavaScript, NodeJS, machine-learning and C sharp",
            }
        )
        self.assertEqual(result["missing"], ["c", "java"])
        self.assertEqual(result["coverage"], 67)
        self.assertEqual(result["evidence"]["js"], "javascript")
        self.assertEqual(result["evidence"]["ml"], "machine-learning")
