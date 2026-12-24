# Personal Multi-Agent AIOps Platform

A Kubernetes-first AIOps platform for investigating infrastructure incidents across Kubernetes, AWS, Azure, and Docker Swarm.

## Current implementation

- FastAPI incident API with create, list, retrieve, and partial-update operations.
- PostgreSQL persistence through SQLAlchemy and Alembic migrations.
- JWT bearer authentication with Argon2 password hashing.
- Tenant-scoped incident data and tenant-local user management.
- Role-based access: admins manage users; admins and operators write incidents; all authenticated roles can read incidents.
- Tenant-scoped audit records for tenant registration, user creation, and incident changes.
- Prometheus-format application metrics with bounded-cardinality route labels.
- Authenticated, tenant-scoped read-only Loki log queries.
- Read-only Kubernetes, Docker Swarm, AWS EC2/RDS, and Azure VM/AKS inventory adapters.
- Provider-neutral infrastructure telemetry schema and authenticated provider capability catalog.
- Automated API tests using an isolated SQLite database.
- Docker Compose development stack with PostgreSQL and optional Ollama.

Infrastructure adapter libraries are implemented and tested with mocked providers. They are not yet connected to customer environments or exposed as credential-taking collection endpoints. AI telemetry analysis and remediation are not implemented.

## Quick start: Docker Compose

Docker Engine and Docker Compose are required.

```bash
cp .env.example .env
# Replace JWT_SECRET with a unique random value before starting.
docker compose up --build
```

API: http://localhost:8000  
Health: http://localhost:8000/health  
OpenAPI: http://localhost:8000/docs

The API container applies Alembic migrations before starting. PostgreSQL data is stored in the named postgres_data volume.

## Quick start: Python / Codespaces

Install dependencies:

```bash
python -m pip install -r requirements-dev.txt
```

The default database is local SQLite. Set DATABASE_URL to use PostgreSQL. For production, configure a unique JWT_SECRET of at least 32 characters and set APP_ENV=production. Never use the example or development secret in a shared environment.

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

## Authentication and tenant bootstrap

Tenant registration is disabled by default. For a local-only first-time bootstrap, set ALLOW_REGISTRATION=true, restart the API, then call POST /auth/register. The first user is created as the tenant administrator. Immediately set ALLOW_REGISTRATION=false again after creating the initial tenant. Do not leave public tenant registration enabled.

Obtain a bearer token with POST /auth/token and send it as Authorization: Bearer <access_token>. Tokens expire after 30 minutes by default. GET /auth/me returns the authenticated user.

Tenant admins can create tenant-local operator or viewer users using POST /users and list them using GET /users. Admins and operators can create/update incidents and view tenant audit logs. All authenticated roles can read incidents.

## API endpoints

- POST /incidents — create an incident.
- GET /incidents — list incidents; supports severity, status, service, limit, and offset.
- GET /incidents/{incident_id} — retrieve a tenant-owned incident.
- PATCH /incidents/{incident_id} — update a tenant-owned incident.
- GET /audit-logs — view tenant-scoped audit events (admin/operator).
- POST /users, GET /users — tenant user management (admin only).
- GET /observability/metrics — Prometheus text metrics (admin/operator).
- GET /observability/logs — read-only Loki logs filtered by tenant_id and service (admin/operator).\n- GET /integrations/providers — supported read-only adapter capabilities (admin/operator).

See docs/observability.md for Loki label requirements and Prometheus scraping guidance. See docs/infrastructure-integrations.md for adapter usage, least-privilege access, and tenant connection requirements.

## Security limitations

This is a development security foundation, not a completed production identity platform. Add rate limiting, HTTPS, secret-manager integration, secure token revocation/refresh, email verification, account recovery, stronger admin provisioning, and security monitoring before production use. Never commit credentials, kubeconfigs, production endpoints, client logs, or customer data. Require human approval for state-changing infrastructure operations.
