# Web Monitor + Summary — How to Run

## Prerequisites

- Python 3.11+
- pip (or Poetry)
- A Groq API key ([https://console.groq.com](https://console.groq.com))

---

## 1. Clone / Extract the Project

```bash
unzip web-monitor.zip -d web-monitor
cd web-monitor
```

---

## 2. Create a Virtual Environment

```bash
python -m venv .venv
source .venv/bin/activate   # Linux / macOS
# .venv\Scripts\activate    # Windows
```

---

## 3. Install Dependencies

```bash
pip install -r requirements.txt
```

Or with Poetry:

```bash
pip install poetry
poetry install
```

---

## 4. Configure Environment Variables

Copy the example env file and fill in your values:

```bash
cp .env.example .env
```

Edit `.env` and set at minimum:

```ini
GROQ_API_KEY=your_groq_api_key_here
GROQ_MODEL=llama-3.1-8b-instant
DATABASE_URL=postgresql+asyncpg://webmonitor:webmonitor123@localhost:5432/webmonitor
```

### Local PostgreSQL Setup (Recommended)

Use Docker to start PostgreSQL locally:

```cmd
docker run --name webmonitor-postgres ^
  -e POSTGRES_USER=webmonitor ^
  -e POSTGRES_PASSWORD=webmonitor123 ^
  -e POSTGRES_DB=webmonitor ^
  -p 5432:5432 ^
  -d postgres:16
```

If you already have PostgreSQL installed locally, create the same DB/user and keep the same `DATABASE_URL` format.

## 5. Run Database Migrations

```bash
alembic upgrade head
```

---

## 6. Start the FastAPI Backend

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

The API will be available at: **http://localhost:8000**

Swagger docs: **http://localhost:8000/docs**

### Key API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/health` | Health check (DB, LLM) |
| POST | `/api/projects/` | Create a project |
| GET | `/api/projects/` | List all projects |
| GET | `/api/projects/{id}` | Get project details |
| DELETE | `/api/projects/{id}` | Delete a project |
| POST | `/api/projects/{id}/links/` | Add a URL to a project |
| GET | `/api/projects/{id}/links/` | List links in a project |
| DELETE | `/api/projects/{id}/links/{link_id}` | Remove a link |
| POST | `/api/monitor/{project_id}/check` | **Trigger monitoring check** |
| GET | `/api/monitor/{project_id}/history` | View project check history |
| GET | `/api/monitor/link/{link_id}/history` | View link check history |

---

## 7. Start the Streamlit Frontend

In a **separate terminal** (with the same virtual environment activated):

```cmd
set API_BASE_URL=http://localhost:8000/api
streamlit run streamlit_app.py --server.port 8501
```

Open your browser at: **http://localhost:8501**

### Using the Frontend

1. **Home tab** — Follow the step-by-step workflow.
2. **Projects & Links tab** — Create a project, then add 3-8 URLs.
3. **Monitor tab** — Select a project link and compare archived snapshots.
4. **History tab** — View past check runs with diffs and summaries.
5. **Status tab** — Refresh backend/DB/LLM connectivity checks.

---

## 8. Project Structure

```
web-monitor/
├── app/
│   ├── __init__.py
│   ├── main.py                  # FastAPI app entry point
│   ├── core/
│   │   ├── config.py            # Settings from .env
│   │   ├── database.py          # Async SQLAlchemy engine + sessions
│   │   ├── logging.py           # Logging setup
│   ├── models/
│   │   ├── base.py              # SQLAlchemy DeclarativeBase
│   │   ├── project.py           # Project model
│   │   ├── link.py              # Link model
│   │   └── check_run.py         # CheckRun model
│   ├── schemas/
│   │   ├── project.py           # Pydantic schemas for projects
│   │   ├── link.py              # Pydantic schemas for links
│   │   ├── check_run.py         # Pydantic schemas for check runs
│   │   └── health.py            # Health check schema
│   ├── services/
│   │   ├── fetcher.py           # Async webpage fetcher + HTML cleaner
│   │   ├── diff_service.py      # Unified diff + added-line extraction
│   │   ├── summary_service.py   # Groq LLM summarisation
│   │   └── monitor.py           # Orchestration service
│   ├── api/
│   │   └── routes/
│   │       ├── projects.py      # Project CRUD endpoints
│   │       ├── links.py         # Link management endpoints
│   │       ├── monitor.py       # Monitor + history endpoints
│   │       └── health.py        # Health check endpoint
│   └── utils/
│       └── validators.py        # URL validation
├── alembic/                     # Alembic migration environment
│   ├── env.py
│   ├── script.py.mako
│   └── versions/
├── streamlit_app.py             # Streamlit frontend
├── alembic.ini                  # Alembic config
├── .env.example                 # Environment variable template
├── requirements.txt             # pip dependencies
├── pyproject.toml               # Poetry config + ruff settings
├── docs/
│   ├── README.md                # Project overview
│   └── HOW_TO_RUN.md            # This file
```

---

## 9. Deployment (Recommended: Render)

### Which Platform Is Best?

- **Render (recommended)**: easiest stable setup for this FastAPI + Streamlit split deployment.
- **Railway (alternative)**: fast onboarding and flexible service/project model.
- **Fly.io (advanced)**: powerful but requires more ops/network setup.

### Environment Variables to Set

- `DATABASE_URL` — PostgreSQL connection string
- `GROQ_API_KEY` — Your Groq API key
- `GROQ_MODEL` — `llama-3.1-8b-instant` (or another supported model)

### Start Commands

- **Backend:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- **Frontend:** `streamlit run streamlit_app.py --server.port $PORT --server.address 0.0.0.0`

Set `API_BASE_URL` in the Streamlit service to point to your deployed backend URL.

### Render Step-by-Step

1. Push repo to GitHub.
2. Create **Backend Web Service** in Render:
	- Build command: `pip install -r requirements.txt`
	- Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
3. Create **Frontend Web Service** in Render:
	- Build command: `pip install -r requirements.txt`
	- Start command: `streamlit run streamlit_app.py --server.port $PORT --server.address 0.0.0.0`
4. Set backend env vars: `DATABASE_URL`, `GROQ_API_KEY`, optionally `GROQ_MODEL`.
5. Set frontend env var: `API_BASE_URL=https://<backend-service>/api`.
6. Deploy both services, then verify from frontend `Status` tab.

### Railway Step-by-Step (Alternative)

1. Create project from GitHub repo.
2. Add backend and frontend services with same start commands.
3. Configure env vars exactly as above.
4. Ensure frontend points `API_BASE_URL` to backend `/api` URL.
5. Deploy and validate status + monitor tabs.

---

## 10. Key Design Decisions

- **SQLAlchemy 2.0 style** with async sessions (`AsyncSession`)
- **UUID primary keys** for all models
- **Service layer pattern** — business logic in `app/services/`, not in routes
- **Async throughout** — no blocking calls in async routes (`httpx`, `asyncpg`)
- **Auto-pruning** — only the latest 5 check runs per URL are kept
- **Graceful LLM failures** — timeouts and errors return descriptive messages instead of crashing
- **PostgreSQL-first** — same database engine for local and production

---

## 11. Wayback Machine Fallback (for blocked pages)

If a live page fetch is blocked (for example `403 Forbidden`), the backend now attempts a Wayback snapshot automatically.

Order of fallback:

1. Live URL fetch with browser-like headers.
2. Wayback "available" API to find closest archived snapshot.
3. Wayback CDX API to find latest HTTP 200 snapshot if needed.
4. Snapshot fetch from `web.archive.org`.

On first run (no local previous check), the app also tries a Wayback historical
window using recent snapshots, so the first summary can show meaningful
historical changes instead of only creating a baseline.

You can test Wayback APIs manually in browser:

```text
https://archive.org/wayback/available?url=https://openai.com/
```

```text
https://web.archive.org/cdx/search/cdx?url=https://openai.com/&output=json&fl=timestamp,original,statuscode,mimetype&filter=statuscode:200&limit=1
```

Then build a snapshot URL:

```text
https://web.archive.org/web/{timestamp}id_/{original_url}
```
