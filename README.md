# Port Decision Support System (Port-DSS)

AI-powered Decision Support System for dynamic berth allocation, truck scheduling, and port resource optimization.

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | React 18 + TypeScript + Tailwind CSS + Recharts |
| Backend | FastAPI + Python 3.11 |
| Database | PostgreSQL 16 + TimescaleDB |
| Cache / PubSub | Redis 7 |
| Optimization | Google OR-Tools (CP-SAT) |
| Real-time | WebSocket (FastAPI native) |
| Container | Docker + Docker Compose |
| CI/CD | GitHub Actions |

## Features

- **Dynamic Berth Allocation** — CP-SAT constraint solver assigns vessels to berths minimizing idle time and conflicts
- **Truck Scheduling** — Priority-queue + VRP resequencing minimizes gate waiting time
- **Crane Optimization** — Assignment solver maximizes moves-per-hour across all cranes
- **Live Dashboard** — WebSocket-powered Gantt charts, KPI bars, and alert feed
- **Explainable Decisions** — Every schedule run produces a human-readable explanation trace
- **Simulation Mode** — Replay historical arrivals or generate synthetic traffic to test the optimizer

## Quick Start

```bash
# 1. Clone
git clone https://github.com/YOUR_USERNAME/port-dss.git
cd port-dss

# 2. Start all services
docker compose up --build

# 3. Run DB migrations
docker compose exec backend alembic upgrade head

# 4. Seed demo data
docker compose exec backend python scripts/seed_demo.py

# 5. Open
#   Frontend  → http://localhost:5173
#   API docs  → http://localhost:8000/docs
#   Metrics   → http://localhost:9090  (Prometheus)
```

## Project Structure

```
port-dss/
├── backend/          # FastAPI application
│   └── port_dss/
│       ├── api/      # Route handlers
│       ├── core/     # Config, DB, Redis, events
│       ├── models/   # SQLAlchemy ORM models
│       ├── schemas/  # Pydantic v2 schemas
│       ├── services/ # Domain logic
│       └── optimization/  # OR-Tools solvers
├── frontend/         # React + Tailwind SPA
├── docker/           # Dockerfiles
├── scripts/          # Seed / utility scripts
└── .github/          # CI/CD workflows
```

## Environment Variables

Copy `backend/.env.example` to `backend/.env` and fill in values before running locally without Docker.

## License

MIT
