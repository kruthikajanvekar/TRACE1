# Prompts Used During Development (Claude + Codex)

Use the following generic prompts to regenerate or extend this project.

## 1) Project Scaffolding

```text
Create a production-structured Python project for a web monitoring app using FastAPI (backend) and Streamlit (frontend). Include folders for api routes, services, models, schemas, core config, and Alembic migrations.
```

## 2) Data Models + Database

```text
Design SQLAlchemy async models for Project, Link, and CheckRun with UUID primary keys and proper relationships. Add constraints for URL/project linkage and keep only the latest 5 check runs per link.
```

## 3) REST API Endpoints

```text
Implement FastAPI endpoints for project CRUD, link management inside a project, monitor trigger, history retrieval, and health checks (database + LLM status). Return clean Pydantic response schemas.
```

## 4) Monitoring + Diff Logic

```text
Build a service layer that fetches webpage content, normalizes HTML to text, compares snapshots, extracts meaningful added lines, and stores check results in the database.
```

## 5) Wayback Fallback

```text
Add Wayback Machine API fallback: when live fetch fails (403/429/5xx/timeout), fetch archived snapshots, continue diff generation, and support first-run historical comparison.
```

## 6) Streamlit Frontend + Deployment

```text
Create a Streamlit UI with tabs for Home, Projects/Links, Monitor, History, and Status. Wire it to backend APIs via API_BASE_URL. Provide deployment notes for PostgreSQL, env vars, and separate backend/frontend start commands.
```
