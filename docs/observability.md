# Observability integrations

The API exposes a small, authenticated observability surface. Integrations are read-only and use configured service URLs; callers cannot supply arbitrary upstream URLs or raw LogQL.

## Application metrics

GET /observability/metrics (requires an admin or operator bearer token).

The endpoint returns Prometheus text exposition data, including:
- aiops_http_requests_total — request count by method, route template, and status code.
- aiops_http_request_duration_seconds — request duration histogram by method and route template.

Metric labels use route templates rather than raw paths to avoid high-cardinality incident IDs. The endpoint is authenticated; configure Prometheus scraping with a dedicated, least-privilege operator credential stored in a mounted secret file (for example, bearer_token_file). Do not put tokens in a Prometheus config committed to Git.

## Loki logs

GET /observability/logs?service=api&since_minutes=60&limit=100 (requires an admin or operator bearer token).

The API builds a fixed LogQL selector containing both the authenticated user's tenant ID and the requested service label. The client cannot provide raw LogQL or a Loki URL. The service label is restricted to letters, digits, underscore, period, and hyphen. since_minutes is bounded to 1–1440 and limit to 1–500.

Loki streams must attach a tenant_id label that exactly matches the tenant UUID used by the API. If the collector does not add this label, the query will return no matching logs. Treat tenant labels as an isolation aid, and also enforce network and storage access controls in Loki; labels alone are not a substitute for backend authorization.

## Configuration

Set PROMETHEUS_URL and LOKI_URL to the internal service URLs. Defaults target local Compose service names. The current API only exports its own application metrics and queries Loki logs; it does not yet proxy arbitrary Prometheus queries or configure collectors automatically.

## Security and operational notes

- Both endpoints require an authenticated admin or operator.
- Upstream calls have bounded connection and total timeouts.
- Upstream failures return 502 without exposing upstream response bodies or credentials.
- Keep Prometheus and Loki on private networks; do not publish their ports publicly.
- Use a separate service credential for Prometheus scraping and store it outside source control.
- No client endpoints, credentials, or production telemetry are included in this repository.
