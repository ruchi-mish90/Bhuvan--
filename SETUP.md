# Setup

## Prerequisites
- Python 3.12+, Node 20+
- A Supabase project (Postgres + Auth + Storage)
- Copy `backend/.env.example` -> `backend/.env` and `frontend/.env.example` -> `frontend/.env`, then fill in your own credentials (Supabase URL/keys, database URL, etc. — see comments in each `.env.example` for where to find each value).

## Run it

```bash
# Backend
cd backend
pip install -r requirements.txt
alembic upgrade head
# then in Supabase SQL editor, run scripts/supabase_rls.sql and
# scripts/supabase_auth_trigger.sql
python scripts/seed_districts.py
uvicorn app.main:app --reload   # http://localhost:8000

# Frontend (separate terminal)
cd frontend
npm install
npm run dev                     # http://localhost:5173
```

Or `docker compose up --build` from `backend/` to run API + Redis + Celery together.

The two are already linked by default: `frontend/.env`'s `VITE_API_BASE_URL` points at
`http://localhost:8000/api`, and `backend/.env`'s `CORS_ORIGINS` allows
`http://localhost:5173`.

## Optional integrations
| Variable | Where to get it | Needed for |
|---|---|---|
| `ANTHROPIC_API_KEY` | console.anthropic.com | AI Assistant page |
| `OPENAQ_API_KEY` | explorer.openaq.org/register | Air quality ingestion |
| `NASA_EARTHDATA_USERNAME` / `PASSWORD` | urs.earthdata.nasa.gov | Authenticated NASA endpoints (`NASA_API_KEY=DEMO_KEY` works for basic testing without this) |
| `VITE_MAPBOX_TOKEN` | mapbox.com | Interactive map (falls back to a schematic view without it) |
| `VITE_CESIUM_ION_TOKEN` | ion.cesium.com/tokens | Digital Twin globe imagery |
