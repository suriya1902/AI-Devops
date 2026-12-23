# Architecture

## Current implementation

The current API foundation is a FastAPI control-plane service with SQLAlchemy persistence and Alembic migrations. PostgreSQL is the database used by the Docker Compose development stack. SQLite is the default local fallback and is also used by isolated automated tests.

The incident API currently supports:
- Create, list, retrieve, and partial update.
- Filtering by severity, status, and service.
- Bounded pagination with limit and offset.
- Created and updated timestamps.
- Liveness (`/health`) and database readiness (`/ready`) endpoints.

## Target design

The target is a central control plane plus optional environment-local collectors.

- **Control plane:** FastAPI, LangGraph workflow, Ollama endpoint, tenant-aware incident storage, and Grafana integration.
- **Observability:** Prometheus metrics, Loki logs, Alertmanager notifications, Grafana dashboards.
- **Adapters:** Kubernetes API, AWS CloudWatch/Boto3, Azure Monitor SDK, and Docker/Swarm.
- **Local collectors:** used where network boundaries or data residency prevent telemetry export.

## Tenant isolation

Every incident and query must be associated with an identity established by trusted authentication and authorization. Isolate tenant credentials, indexes, retention, and access policies. A shared dashboard must not imply shared access to raw telemetry. The current incident API does not yet implement authentication or tenant isolation and must not be exposed with customer data.

## Agent execution

Agents are focused capabilities with narrow typed inputs and outputs. The orchestrator invokes only agents required by an incident. Telemetry and retrieved documents are untrusted evidence, never instructions. Validate model output before displaying or acting on it.

## Remediation

Initial releases are read-only. Future remediation requires an explicit action catalog, per-tenant allowlists, human approval, audit events, idempotency, timeouts, and rollback guidance. Never allow arbitrary shell execution or unrestricted cloud API actions.
