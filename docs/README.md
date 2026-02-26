# Web Monitor

Web Monitor tracks webpage changes, stores snapshots, generates diffs, and creates short AI summaries with snippet citations.

## Project Info

- Create projects and manage monitored links.
- Run checks to detect page updates over time.
- View before/after diffs and evidence snippets.
- Generate concise summaries from detected changes.
- Keep only the latest 5 check runs per link.
- Expose health checks for backend, database, and LLM connectivity.

## Tech Stack

- Backend: FastAPI, Uvicorn, Pydantic
- Frontend: Streamlit
- Database Layer: SQLAlchemy + Alembic
- Database (Local + Production): PostgreSQL (`postgresql+asyncpg`)
- HTTP/Parsing: HTTPX, BeautifulSoup
- LLM Integration: Groq API

## Wayback Machine API

Yes, Wayback Machine API is integrated as a fallback:

- If live fetch fails (`403`, `429`, timeout, `5xx`), the app requests archived snapshots.
- The monitor flow continues with archived HTML for diff and summary generation.
- On first run (with no local history), the app can use historical snapshots to provide meaningful comparison immediately.

## Run Locally

1. Open terminal in project root:

```bash
cd web-monitor
```

2. Create virtual environment:

```bash
python -m venv .venv
```

3. Activate virtual environment:

```cmd
.venv\Scripts\activate.bat
```

4. Install dependencies:

```bash
pip install -r requirements.txt
```

5. Create environment file:

```bash
copy .env.example .env
```

6. Set required values in `.env`:

```ini
GROQ_API_KEY=your_groq_api_key
DATABASE_URL=postgresql+asyncpg://webmonitor:webmonitor123@localhost:5432/webmonitor
```

7. Start backend:

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

8. Start frontend (new terminal):

```bash
streamlit run streamlit_app.py --server.address 0.0.0.0 --server.port 8501
```

9. Open:

- Frontend: `http://localhost:8501`
- API Docs: `http://localhost:8000/docs`

## Deployment Note

Use PostgreSQL in both local and production. Run Alembic migrations and set all required environment variables (`GROQ_API_KEY`, `DATABASE_URL`, `API_BASE_URL`, and related service settings).

## Final Note

This is how we built the project: a clean FastAPI + Streamlit architecture with reliable change tracking, archive fallback via Wayback, and PostgreSQL-backed data storage across environments.
