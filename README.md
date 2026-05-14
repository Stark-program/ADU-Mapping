# ADU Marketing Tool

Automated discovery of ADU-eligible properties for contractor outbound marketing. Scans target areas, evaluates eligibility, scores leads, and generates satellite composite images showing where ADUs can be placed.

## Architecture

- **Frontend:** Next.js 14 (App Router) + Mapbox GL JS
- **Backend:** Python FastAPI + SQLAlchemy + Celery
- **Database:** PostgreSQL 16 + PostGIS 3.4
- **Task Queue:** Celery + Redis
- **External APIs:** Regrid (parcel data), Mapbox (imagery), BatchSkipTracing (contact enrichment)

## Getting Started

### Prerequisites

- Docker & Docker Compose
- Node.js 20+
- pnpm (install once: `corepack enable` then `corepack prepare pnpm@10.6.4 --activate`, or use the version in `frontend/package.json` → `packageManager`)
- Python 3.12+

### Environment Variables

Copy `.env.example` to `.env` and fill in your API keys:

```bash
cp .env.example .env
```

### Start Infrastructure

```bash
docker compose up -d
```

This starts PostgreSQL+PostGIS and Redis.

### Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate  # or .venv\Scripts\activate on Windows
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload
```

Backend runs at http://localhost:8000. API docs at http://localhost:8000/docs.

### Frontend

```bash
cd frontend
pnpm install
pnpm dev
```

Frontend runs at http://localhost:3000.

## Project Structure

```
ADU-Mapping/
├── backend/              # FastAPI backend
│   ├── app/
│   │   ├── api/          # Route handlers
│   │   ├── models/       # SQLAlchemy models
│   │   ├── services/     # Business logic
│   │   ├── workers/      # Celery tasks
│   │   └── main.py       # FastAPI app entry
│   ├── rules/            # Jurisdiction eligibility configs
│   ├── alembic/          # DB migrations
│   └── requirements.txt
├── frontend/             # Next.js frontend
│   ├── src/app/          # App Router pages
│   └── src/components/   # React components
├── docker-compose.yml
└── .env.example
```
