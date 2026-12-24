# Infrastructure integration layer

This milestone adds read-only inventory adapters and a provider-neutral telemetry schema. It does not yet connect to customer environments or expose an API that accepts credentials.

## Supported inventory

| Provider | Read-only inventory |
| --- | --- |
| Kubernetes | Nodes, namespace pods, namespace deployments |
| Docker Swarm | Nodes, services, tasks |
| AWS | EC2 instances, RDS instances |
| Azure | Virtual machines, AKS clusters |

All adapters return InfrastructureResource records with provider, resource type, resource ID, display name, normalized state, optional region/namespace, observation time, and non-secret metadata.

## Adapter usage

### Kubernetes

Call collect_kubernetes_inventory(base_url, token, namespace="default"). The adapter uses GET-only Kubernetes API requests for nodes, pods, and deployments. It validates the namespace and endpoint URL, verifies TLS by default, and applies bounded request timeouts.

Use a dedicated service account with only get/list permissions for the required resource types. Never use a cluster-admin token.

### Docker Swarm

Call collect_swarm_inventory(base_url, token=None). The adapter expects a protected HTTP(S) Docker API proxy exposing the Engine API's /nodes, /services, and /tasks endpoints. It does not open a raw Docker socket or provide arbitrary command execution.

Do not expose an unauthenticated Docker TCP endpoint. Prefer a mutually authenticated TLS proxy and a dedicated read-only access policy.

### AWS

Call collect_aws_inventory(ec2_client, rds_client, region) with pre-authenticated boto3 clients. The adapter only calls describe_instances and describe_db_instances. Use an IAM role with only ec2:DescribeInstances and rds:DescribeDBInstances.

### Azure

Call collect_azure_inventory(compute_client, containers_client, resource_group=None) with pre-authenticated Azure SDK clients. It only lists VM and AKS resources. Assign a least-privilege Reader role at the narrowest practical scope.

## Tenant and credential boundary

These are library adapters, not tenant-connected integrations yet. Credentials are injected by the caller and are never stored, logged, or returned by the adapters. Do not configure one shared customer credential globally and assume tenant isolation. Before enabling API-driven collection, implement encrypted per-tenant connection records, secret-manager references, explicit connection ownership, RBAC, and audit events. Each tenant must only receive inventory collected with that tenant's own connection.

## Safety

- No write, update, delete, restart, exec, or remediation operations are implemented.
- No raw shell or Docker socket access is used.
- Kubernetes and Docker adapters only issue fixed GET requests.
- HTTP(S) endpoints must be absolute and must not embed username/password, query strings, or fragments.
- TLS verification is enabled for internally-created HTTP clients.
- Requests have connection and total timeouts.
- AWS/Azure SDK clients are supplied by the caller so credential acquisition and lifecycle remain outside the adapter.
- Metadata should be reviewed before persistence; never add secret values, environment variables, tokens, or full configuration dumps.

## Next integration work

1. Add encrypted per-tenant integration connection records and secret-manager references.
2. Add a controlled connection test endpoint and tenant-scoped inventory collection.
3. Persist inventory snapshots and change history.
4. Add Prometheus/Grafana dashboards and alert correlation.
5. Add environment-local collectors for networks that cannot expose control-plane APIs.
