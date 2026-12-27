"""Supabase REST store. Requests use a publishable key limited by row policies."""

import json
import os
import re
from datetime import datetime
from http.client import IncompleteRead
from urllib.parse import quote
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from core.analysis import field

STATES = {
    "deskly": ["Open", "In progress", "Waiting", "Resolved", "Closed"],
    "jobs": ["Saved", "Applied", "Interview", "Offer", "Closed"],
}
COLUMNS = "id,app,title,notes,state,priority,revision,created_at,updated_at"
PAGE_SIZE = 100
ITEM_ID = re.compile(r"[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}")


class Conflict(Exception):
    pass


def editable(data, app):
    if not isinstance(data, dict):
        raise ValueError("Each record must be an object.")
    state = data.get("state", STATES[app][0])
    priority = data.get("priority", "Medium")
    if state not in STATES[app] or priority not in ("Low", "Medium", "High", "Urgent"):
        raise ValueError("Check the status and priority.")
    return dict(
        title=field(data, "title", 140),
        notes=field(data, "notes", 2500, False),
        state=state,
        priority=priority,
    )


def after(cursor):
    if not isinstance(cursor, dict):
        raise ValueError("Invalid page cursor.")
    item_id = field(cursor, "id", 36)
    try:
        stamp = datetime.fromisoformat(field(cursor, "updated_at", 40))
    except ValueError:
        raise ValueError("Invalid page timestamp.") from None
    if not ITEM_ID.fullmatch(item_id) or stamp.tzinfo is None:
        raise ValueError("Invalid page cursor.")
    stamp = quote(stamp.isoformat(), safe="")
    return f"&or=(updated_at.lt.{stamp},and(updated_at.eq.{stamp},id.lt.{item_id}))"


def work(data, token):
    app = data.get("app")
    action = data.get("action")
    if app not in STATES or action not in [
        "list",
        "create",
        "update",
        "delete",
        "restore",
    ]:
        raise ValueError("Unknown queue action.")
    params = "select=" + COLUMNS + "&app=eq." + app
    method = {
        "list": "GET",
        "create": "POST",
        "update": "PATCH",
        "delete": "DELETE",
        "restore": "POST",
    }[action]
    if action == "list":
        params += f"&order=updated_at.desc,id.desc&limit={PAGE_SIZE + 1}"
        if "cursor" in data:
            params += after(data["cursor"])
    if action in ("update", "delete"):
        item_id = field(data, "id", 36)
        revision = data.get("revision")
        if (
            not ITEM_ID.fullmatch(item_id)
            or type(revision) is not int
            or not 1 <= revision <= 2147483647
        ):
            raise ValueError("Specify a valid ID and revision.")
        params += f"&id=eq.{item_id}&revision=eq.{revision}"
    body = None
    if action in ("create", "update"):
        obj = editable(data, app)
        if action == "create":
            obj["app"] = app
        body = json.dumps(obj).encode()
    if action == "restore":
        records = data.get("records")
        if not isinstance(records, list) or not 1 <= len(records) <= 25:
            raise ValueError("Restore 1–25 records per batch.")
        # Validate the entire batch first. Never accept supplied owners, IDs or revisions.
        body = json.dumps(
            [dict(editable(item, app), app=app) for item in records]
        ).encode()
    base = os.environ["SUPABASE_URL"].strip().rstrip("/")
    req = Request(
        base + "/rest/v1/work_items?" + params,
        data=body,
        method=method,
        headers={
            "Content-Type": "application/json",
            "Prefer": "return=representation",
            "apikey": os.environ["SUPABASE_PUBLISHABLE_KEY"].strip(),
            "x-workspace-token": token,
        },
    )
    # Retry only reads. A lost response to a write can mean it already committed.
    for attempt in range(2):
        try:
            with urlopen(req, timeout=10) as resp:
                items = json.load(resp)
            break
        except HTTPError as err:
            if method != "GET" or attempt or err.code not in (502, 503, 504):
                raise RuntimeError("Database request failed " + str(err.code)) from None
        except (URLError, TimeoutError, ConnectionError, IncompleteRead):
            if method != "GET" or attempt:
                raise RuntimeError("Database connection lost") from None
    if not items and action != "list":
        raise Conflict()
    if action == "list" and len(items) > PAGE_SIZE:
        end = items[PAGE_SIZE - 1]
        return {
            "items": items[:PAGE_SIZE],
            "next_cursor": {k: end[k] for k in ["id", "updated_at"]},
        }
    return {"items": items}
