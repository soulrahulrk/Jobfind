"""Supabase REST store. Requests use a publishable key limited by row policies."""

import json
import os
import re
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from core.analysis import field

STATES = {
    "deskly": ["Open", "In progress", "Waiting", "Resolved", "Closed"],
    "jobs": ["Saved", "Applied", "Interview", "Offer", "Closed"],
}
COLUMNS = "id,app,title,notes,state,priority,revision,created_at,updated_at"


class Conflict(Exception):
    pass


def work(data, token):
    app = data.get("app")
    action = data.get("action")
    if app not in STATES or action not in ["list", "create", "update", "delete"]:
        raise ValueError("Unknown queue action.")
    params = "select=" + COLUMNS + "&app=eq." + app
    method = {"list": "GET", "create": "POST", "update": "PATCH", "delete": "DELETE"}[
        action
    ]
    if action == "list":
        params += "&order=updated_at.desc&limit=250"
    if action in ("update", "delete"):
        item_id = field(data, "id", 36)
        revision = data.get("revision")
        if (
            not re.fullmatch("[0-9a-f-]{36}", item_id)
            or type(revision) is not int
            or revision < 1
        ):
            raise ValueError("Specify a valid ID and revision.")
        params += f"&id=eq.{item_id}&revision=eq.{revision}"
    body = None
    if action in ("create", "update"):
        state = data.get("state", STATES[app][0])
        priority = data.get("priority", "Medium")
        if state not in STATES[app] or priority not in (
            "Low",
            "Medium",
            "High",
            "Urgent",
        ):
            raise ValueError("Check the status and priority.")
        obj = dict(
            title=field(data, "title", 140),
            notes=field(data, "notes", 2500, False),
            state=state,
            priority=priority,
        )
        if action == "create":
            obj["app"] = app
        body = json.dumps(obj).encode()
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
    try:
        with urlopen(req, timeout=12) as resp:
            items = json.load(resp)
    except HTTPError as err:
        raise RuntimeError("Database request failed " + str(err.code)) from None
    except (URLError, TimeoutError):
        raise RuntimeError("Database timeout") from None
    if not items and action != "list":
        raise Conflict()
    return {"items": items}
