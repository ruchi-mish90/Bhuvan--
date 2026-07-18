# Climate & Disaster Intelligence Platform — Backend

Production FastAPI backend for the existing React + TypeScript + Vite frontend.
Replaces all `src/data/*.ts` mock files with real APIs backed by Supabase
Postgres, NASA Earth science APIs, and a Celery/Redis pipeline.

## Stack

| Layer | Technology |
|---|---|
| API | FastAPI + Pydantic v2, async |
| ORM / migrations | SQLAlchemy 2.0 (async) + Alembic |
| Database | Supabase PostgreSQL |
| Auth | Supabase Auth (JWT verified server-side) |
| Cache / broker | Redis |
| Background jobs | Celery (worker + beat) |
| Real-time | WebSockets + Redis pub/sub |
| External data | NASA POWER, FIRMS, GIBS (live); ISRO Bhuvan (stubbed, mock mode) |
| Reports | ReportLab (PDF) → Supabase Storage |
| AI Assistant | Anthropic Claude API |
| Deployment | Docker, Docker Compose, Nginx, GitHub Actions |

## Project layout

```
backend/
├── app/
│   ├── api/            # FastAPI routers (one file per frontend page/domain)
│   ├── core/            # db session, security (JWT), logging, supabase client
│   ├── config/           # pydantic-settings config
│   ├── models/           # SQLAlchemy ORM models (12 tables)
│   ├── schemas/          # Pydantic request/response schemas
│   ├── services/         # business logic, orchestrates repos + integrations
│   ├── repositories/     # DB query layer (one per model)
│   ├── middleware/       # CORS (in main.py), error handling, request logging
│   ├── websocket/        # connection manager + Redis pub/sub bridge
│   ├── workers/          # Celery app + scheduled/triggered tasks
│   ├── pipeline/         # fetch -> validate -> clean -> transform -> aggregate -> store
│   ├── integrations/
│   │   ├── nasa/         # POWER, FIRMS, GIBS clients (real, public APIs)
│   │   └── isro/         # Bhuvan client (real interface, mock-mode responses)
│   ├── ai/                # (reserved for future model-specific prompt templates)
│   ├── utils/
│   └── main.py
├── alembic/               # migrations
├── tests/                 # unit + integration (pytest)
├── scripts/                # seed_districts.py, backfill_climate.py, supabase SQL
├── docker/                 # Dockerfiles (api/worker/prod) + nginx.conf
├── requirements.txt
├── docker-compose.yml       # local dev stack
└── docker-compose.prod.yml   # production stack (+ Nginx)
```

## Getting started (local dev)

1. **Create a Supabase project** (or use an existing one) and run, in the SQL editor:
   - Nothing yet — migrations create the schema (step 4).
2. **Copy env vars**
   ```bash
   cp .env.example .env
   # fill in SUPABASE_URL, SUPABASE_*_KEY, DATABASE_URL, NASA_API_KEY, ANTHROPIC_API_KEY
   ```
3. **Install dependencies** (or skip and use Docker, step 6)
   ```bash
   pip install -r requirements.txt
   ```
4. **Run migrations**
   ```bash
   alembic upgrade head
   ```
5. **Apply Supabase-specific SQL** (RLS policies + auth trigger), in the Supabase SQL editor:
   - `scripts/supabase_rls.sql`
   - `scripts/supabase_auth_trigger.sql`
6. **Seed reference data**
   ```bash
   python scripts/seed_districts.py
   ```
7. **Run everything with Docker Compose** (API + Redis + Celery worker/beat + Flower)
   ```bash
   docker compose up --build
   ```
   Or run the API alone without Docker:
   ```bash
   uvicorn app.main:app --reload
   ```
8. **Point the frontend at the API.** In the frontend's `.env`:
   ```
   VITE_API_BASE_URL=http://localhost:8000/api
   VITE_WS_URL=ws://localhost:8000/ws
   ```
   See `frontend-integration/` for the Axios client, TS types, and React Query
   hooks that replace `src/data/*.ts`.

9. **Backfill historical climate data** (optional, populates charts with more than 1 day of history)
   ```bash
   python scripts/backfill_climate.py 2025-01-01 2025-12-31
   ```

## Real-time architecture note

WebSocket connections are held in-memory per FastAPI process
(`app/websocket/connection_manager.py`). Since Celery workers run in
separate processes/containers, broadcasts (new alerts, simulation
progress) are published to a Redis channel
(`app/websocket/redis_broadcaster.py`) that every FastAPI replica
subscribes to on startup and fans out to its own local WebSocket clients.
This also makes broadcasts work correctly behind Nginx with multiple API
replicas.

## ISRO Bhuvan integration status

ISRO Bhuvan does not offer a public self-serve API key (unlike NASA). The
client in `app/integrations/isro/bhuvan_client.py` is written against
Bhuvan's documented request shape and runs in `mock` mode by default
(`ISRO_INTEGRATION_MODE=mock` in `.env`), returning clearly-labeled
placeholder data. Once NRSC provisions credentials, set
`ISRO_INTEGRATION_MODE=live` and `ISRO_BHUVAN_API_KEY` — no other code
changes are required.

## Testing

```bash
pytest                       # all tests
pytest -m unit               # fast, no DB required
pytest -m integration        # requires Postgres (see tests/conftest.py)
pytest --cov=app             # with coverage
```

## Deployment

- `docker-compose.prod.yml` runs the API (Gunicorn+Uvicorn workers), 2x
  Celery worker replicas, Celery beat, Redis, and Nginx.
- `.github/workflows/backend-ci.yml` lints (ruff), tests (pytest against a
  Postgres + Redis service container), and on push to `main` builds/pushes
  API and worker images to GHCR. The final `deploy` job is a stub — wire it
  to your host (SSH + `docker compose pull && up -d`) or platform of choice.

## Debugging checklist

- **CORS errors**: confirm `CORS_ORIGINS` in `.env` exactly matches the
  frontend origin (including port), and that credentials mode matches
  (`allow_credentials=True` requires an explicit origin, not `*`).
- **401 on every request**: the frontend must send the Supabase session's
  `access_token` as `Authorization: Bearer <token>`; verify
  `SUPABASE_JWT_SECRET` matches the project's JWT secret (Supabase
  dashboard → Settings → API).
- **DB connection errors**: use the Supabase **session pooler** connection
  string for `DATABASE_URL` (not the direct connection) if running
  serverless/many workers.
- **WebSocket not receiving broadcasts from Celery**: confirm `REDIS_URL`
  is identical between the API and worker containers/processes.
