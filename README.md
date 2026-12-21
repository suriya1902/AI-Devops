# Personal Multi-Agent AIOps Platform

A Kubernetes-first AIOps platform for investigating infrastructure incidents across Kubernetes, AWS, Azure, and Docker Swarm.

## Initial scope
- Read-only observability integrations.
- Local LLM inference through Ollama.
- Focused agents coordinated by LangGraph.
- Tenant-aware incident workflows.
- Kubernetes deployment with Helm.

## Quick start

Python 3.11+, Docker Engine, and Docker Compose are required.

```bash
cp .env.example .env
docker compose up --build
```

API: http://localhost:8000
Health: http://localhost:8000/health
OpenAPI: http://localhost:8000/docs

The initial API is only a scaffold. It does not yet query cloud infrastructure, analyze telemetry, or execute remediation.

## Security
Never commit credentials, kubeconfigs, production endpoints, client logs, or customer data. Integrations default to read-only. Keep tenant data isolated. Treat telemetry as untrusted input. Require human approval for state-changing operations.

See AGENTS.md and docs/ for project guidance.