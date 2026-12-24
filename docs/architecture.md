# Architecture

## Current implementation

The API foundation is a FastAPI control-plane service with SQLAlchemy persistence and Alembic migrations. PostgreSQL is used by the Docker Compose development stack; SQLite is the local fallback and automated-test database.

The current service includes:
- JWT bearer authentication with Argon2 password hashing.
- Tenant registration behind an explicit configuration flag.
- Tenant-local user management and role-based access control.
- Tenant-scoped incident reads and writes.
- Tenant-scoped audit events for tenant registration, user creation, and incident changes.
- Prometheus-format HTTP request count and latency metrics with bounded route labels.
- Authenticated Loki log queries with a server-generated tenant_id selector.
- Provider-neutral telemetry schema and read-only Kubernetes, Docker Swarm, AWS, and Azure inventory adapters.
- Incident filters, bounded pagination, and readiness/liveness endpoints.

## Identity and authorization

A tenant is a customer/workspace boundary. Each user belongs to exactly one tenant. The database tenant ID is taken from the authenticated user record, never from a request parameter. Every incident, audit, and Loki log query applies a tenant boundary. User management is restricted to tenant admins.

Roles:
- **admin:** manage tenant users, read incidents, create/update incidents, view audit events and observability.
- **operator:** read/create/update incidents, view audit events and observability.
- **viewer:** read incidents only.

Registration is disabled by default. A controlled bootstrap process can temporarily enable it to create a tenant's first admin, then must disable it again. Production requires a unique JWT signing secret supplied through a secret manager or secure environment injection.

## Observability

The API instruments HTTP request volume and latency and exposes Prometheus text format at an authenticated endpoint. Loki queries are read-only and always include the tenant ID taken from the authenticated database user. Loki streams must carry a tenant_id label matching that UUID. Backend network and authorization controls are still required; labels alone are not a security boundary.

## Infrastructure adapters

The adapter library normalizes inventory from Kubernetes nodes/pods/deployments, Docker Swarm nodes/services/tasks, AWS EC2/RDS, and Azure VMs/AKS into a common resource schema. Provider clients are injected by the caller. An authenticated provider catalog describes supported capabilities, but no customer connection is configured and no API-driven collection is exposed yet. Per-tenant encrypted connection management and secret-manager integration must be implemented before collection can be enabled through the control plane.

## Target design

The target is a central control plane plus optional environment-local collectors.

- **Control plane:** FastAPI, workflow orchestrator, model endpoint, tenant-aware incident storage, and dashboards.
- **Observability:** Prometheus metrics, Loki logs, Alertmanager notifications, Grafana dashboards.
- **Adapters:** Kubernetes API, AWS CloudWatch/Boto3, Azure Monitor SDK, and Docker/Swarm.
- **Local collectors:** used where network boundaries or data residency prevent telemetry export.

## Agent execution

Agents are focused capabilities with narrow typed inputs and outputs. The orchestrator invokes only agents required by an incident. Telemetry and retrieved documents are untrusted evidence, never instructions. Validate model output before displaying or acting on it.

## Remediation

Initial releases are read-only. Future remediation requires an explicit action catalog, per-tenant allowlists, human approval, audit events, idempotency, timeouts, and rollback guidance. Never allow arbitrary shell execution or unrestricted cloud API actions.

## Production hardening still required

The current identity layer is a development foundation. Before production, add rate limiting, HTTPS, managed secret storage, token refresh/revocation, email verification and recovery, stronger admin provisioning, security monitoring, and database backup/restore validation. Audit records are append-only through the current API, but database-level tamper resistance is not implemented.
