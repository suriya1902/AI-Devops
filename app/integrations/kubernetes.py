import httpx

from app.integrations.common import SERVICE_NAME, get_json, resource
from app.schemas.telemetry import InfrastructureResource


def collect_kubernetes_inventory(
    base_url: str,
    token: str,
    namespace: str = "default",
    client: httpx.Client | None = None,
) -> list[InfrastructureResource]:
    """Read nodes, pods, and deployments from a Kubernetes API server."""
    if not SERVICE_NAME.fullmatch(namespace):
        raise ValueError("Invalid Kubernetes namespace")
    if not token.strip():
        raise ValueError("A Kubernetes bearer token is required")

    own_client = client is None
    http = client or httpx.Client(verify=True)
    try:
        results: list[InfrastructureResource] = []
        nodes = get_json(http, base_url, "/api/v1/nodes", token)
        for item in nodes.get("items", []):
            status = item.get("status", {})
            conditions = status.get("conditions", [])
            ready = next(
                (c.get("status") for c in conditions if c.get("type") == "Ready"),
                "Unknown",
            )
            meta = item.get("metadata", {})
            results.append(
                resource(
                    "kubernetes", "node", meta.get("uid", meta.get("name", "unknown")),
                    meta.get("name", "unknown"), "ready" if ready == "True" else "not_ready",
                    metadata={"kubelet_version": status.get("nodeInfo", {}).get("kubeletVersion")},
                )
            )

        pods = get_json(http, base_url, f"/api/v1/namespaces/{namespace}/pods", token)
        for item in pods.get("items", []):
            meta, status = item.get("metadata", {}), item.get("status", {})
            results.append(
                resource(
                    "kubernetes", "pod", meta.get("uid", meta.get("name", "unknown")),
                    meta.get("name", "unknown"), status.get("phase", "unknown"),
                    namespace=meta.get("namespace", namespace),
                    metadata={"node_name": item.get("spec", {}).get("nodeName")},
                )
            )

        deployments = get_json(
            http, base_url, f"/apis/apps/v1/namespaces/{namespace}/deployments", token
        )
        for item in deployments.get("items", []):
            meta, status = item.get("metadata", {}), item.get("status", {})
            desired = item.get("spec", {}).get("replicas", 1)
            ready = status.get("readyReplicas", 0)
            results.append(
                resource(
                    "kubernetes", "deployment", meta.get("uid", meta.get("name", "unknown")),
                    meta.get("name", "unknown"),
                    "healthy" if ready >= desired else "degraded",
                    namespace=meta.get("namespace", namespace),
                    metadata={"desired_replicas": desired, "ready_replicas": ready},
                )
            )
        return results
    finally:
        if own_client:
            http.close()
