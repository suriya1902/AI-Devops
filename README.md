# Personal Multi-Agent AIOps Platform

A Kubernetes-first AIOps platform for investigating infrastructure incidents across Kubernetes, AWS, Azure, and Docker Swarm.

## Current implementation

- FastAPI incident API with create, list, retrieve, and partial-update operations.
- PostgreSQL persistence through SQLAlchemy.
- Alembic-managed database schema migrations.
- Incident filtering by severity, status, and service, with pagination.
- Automated API tests using an isolated SQLite test database.
- Docker Compose development stack with PostgreSQL and optional Ollama.

The platform does not yet query cloud infrastructure, analyze telemetry, or execute remediation. Integrations are planned and will remain read-only by default.

## Quick start: Docker Compose

Docker Engine and Docker Compose are required.

```bash
cp .env.example .env
docker compose up --build
```

API: http://localhost:8000  
Health: http://localhost:8000/health  
OpenAPI: http://localhost:8000/docs

The API container applies Alembic migrations before starting. PostgreSQL data is stored in the named `postgres_data` volume.

## Quick start: Python / Codespaces

Python 3.11+ and a reachable PostgreSQL instance are required for persistent local use. Install dependencies:

```bash
python -m pip install -r requirements-dev.txt
```

For a local SQLite development database, leave `DATABASE_URL` unset. The default is `sqlite:///./aiops.db`.

For PostgreSQL, set `DATABASE_URL` to a SQLAlchemy URL, for example:

```bash
export DATABASE_URL='postgresql+psycopg://USER:PASSWORD@HOST:5432/DATABASE'
```

Run migrations and start the API:

```bash
python -m alembic upgrade head
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Run tests and lint:

```bash
python -m pytest -v
python -m ruff check .
```

Tests use a temporary in-memory SQLite database and do not need a running PostgreSQL server.

## Incident API

- `POST /incidents` — create an incident.
- `GET /incidents` — list incidents; supports `severity`, `status`, `service`, `limit`, and `offset`.
- `GET /incidents/{incident_id}` — retrieve one incident.
- `PATCH /incidents/{incident_id}` — update title, description, severity, service, or status.

Allowed severity values: `low`, `medium`, `high`, `critical`.  
Allowed status values: `open`, `acknowledged`, `investigating`, `resolved`, `closed`.

## Security

Never commit credentials, kubeconfigs, production endpoints, client logs, or customer data. The Compose database password is for local development only. Use managed secrets and restricted database credentials outside local environments. Integrations default to read-only. Keep tenant data isolated. Treat telemetry as untrusted input. Require human approval for state-changing operations.

See AGENTS.md and docs/ for project guidance.
