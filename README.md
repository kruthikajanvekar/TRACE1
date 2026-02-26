# Web Monitor

Track webpage changes for links you care about (pricing/docs/policy), generate diffs, and summarize updates with snippet citations.

## What This App Does

- Create projects to group links.
- Add links per project (3 to 8 allowed for monitoring checks).
- Compare archived snapshots to view historical page changes.
- Generate short AI summaries with snippet citation markers like `[S1]`.
- Keep only the latest 5 check runs per link.
- Show system status for backend, database, and LLM.
- Automatically falls back to Wayback Machine snapshots when live fetch is blocked.

## Quick Run

1. Create and activate a virtual environment.
2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Configure environment variables:

```bash
cp .env.example .env
```

Set at least:

```ini
GROQ_API_KEY=your_key
DATABASE_URL=sqlite+aiosqlite:///./webmonitor.db
```

4. Start backend:

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

5. Start frontend in another terminal:

```bash
streamlit run streamlit_app.py --server.port 8501
```

6. Open:
- Frontend: `http://localhost:8501`
- API docs: `http://localhost:8000/docs`

## Done

- Home page with clear steps.
- Projects and link management UI.
- Input validation for empty/invalid URLs (frontend + backend).
- Monitor flow with snapshot comparison.
- Diff view and snippet evidence display.
- Summary generation with citation-oriented prompt.
- Status page with backend/database/LLM checks.
- Last 5 checks retained per link.

## Not Done Yet

- Alert channels (email/Slack/webhook).
- Scheduled automatic checks (currently manual trigger).
- Rich citation verification (the model is instructed to cite snippet IDs, but citations are not strictly validated server-side).

## Notes

For fuller setup and deployment notes, see `HOW_TO_RUN.md`.

## Deployment Guide

### Recommended Platform

**Render** is the best default for this project because it is simple, has stable web service support, easy environment variable management, and managed PostgreSQL if you need it.

**Railway** is a good alternative if you prefer faster setup and a more flexible project workspace UI.

### Deploy on Render (Recommended)

1. Push this repo to GitHub.
2. Create two Render Web Services from the same repo.
3. Service A (backend):
	Command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
4. Service B (frontend):
	Command: `streamlit run streamlit_app.py --server.address 0.0.0.0 --server.port $PORT`
5. Set backend env vars:
	- `DATABASE_URL` (PostgreSQL recommended in production)
	- `GROQ_API_KEY`
	- `GROQ_MODEL` (optional)
6. Set frontend env var:
	- `API_BASE_URL` = backend URL + `/api`
7. Open frontend URL and validate `Status` tab.

### Deploy on Railway (Alternative)

1. Create a new Railway project from GitHub repo.
2. Add two services (backend + frontend) with same commands above.
3. Add env vars exactly as listed for Render.
4. Expose both services and set frontend `API_BASE_URL` to backend `/api` URL.

## Wayback API Usage

The backend now uses this strategy:

1. Try live URL fetch.
2. If blocked/failing (for example `403`, `429`, `5xx`, timeout), query Wayback for a snapshot.
3. Fetch the snapshot HTML and continue diff + summary flow.

Additionally, on a first run with no local history, the app attempts a Wayback
historical window (older snapshot -> newer snapshot) so you can see meaningful
past changes immediately.

Useful Wayback endpoints:

- Availability API:

```text
https://archive.org/wayback/available?url=https://example.com
```

- CDX API (latest HTTP 200 snapshot metadata):

```text
https://web.archive.org/cdx/search/cdx?url=https://example.com&output=json&fl=timestamp,original,statuscode,mimetype&filter=statuscode:200&limit=1
```

- Snapshot fetch URL pattern:

```text
https://web.archive.org/web/{timestamp}id_/{original_url}
```
