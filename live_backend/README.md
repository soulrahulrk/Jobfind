# Jobfind live backend

[Open the hosted workflow](https://rahul-live-tools.vercel.app/jobs/) · [Shared release source](https://github.com/soulrahulrk/rahul-live-tools) · [API details and tests](https://github.com/soulrahulrk/rahul-live-tools/blob/main/API.md)

This directory packages the jobs route from the shared Python backend as an independent service. The public deployment runs the shared handler. The original application and its standalone examples are preserved separately.

Run from this directory with Python 3.13. Use `python -m unittest discover` for local tests and `python server.py` to start a loopback server on port 8765. Send JSON to `POST /api/index` on that server. The optional Vercel project root for a standalone API is this directory.

```json
{
  "app": "jobs",
  "skills": "Python, SQL",
  "description": "Python graduate developer"
}
```

Queues use a 90-day browser cookie and Supabase RLS. For a new, empty database, apply database/schema.sql once and provide SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY as server variables. The shared deployment already has this schema. Clearing the cookie loses access. Use a same-origin frontend and omit confidential information. The unit tests mock HTTP. The shared browser suite checks the deployed database.

Lists use 100-row cursor pages. Supply next_cursor as cursor on subsequent requests. Backups restore up to 25 editable records at a time. The web client skips exact matches and verifies uncertain writes. Keep backups private. The skill match includes a small alias dictionary. The evidence field shows each matched term.

Initialize with a list action. When verify_cookie is true, repeat list with require_workspace set to true. Handle HTTP 428 by enabling cookies and refreshing. Writes need the cookie. On 409, compare the latest revision with the unsaved draft before trying another edit.
