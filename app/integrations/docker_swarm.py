import httpx

from app.integrations.common import get_json, resource
from app.schemas.telemetry import InfrastructureResource


def collect_swarm_inventory(
    base_url: str,
    token: str | None = None,
    client: httpx.Client | None = None,
) -> list[InfrastructureResource]:
    """Read Swarm nodes, services, and tasks from a protected Docker API proxy."""
    own_client = client is None
    http = client or httpx.Client(verify=True)
    try:
        results: list[InfrastructureResource] = []
        for item in get_json(http, base_url, "/nodes", token).get("items", []):
            spec, status = item.get("Spec", {}), item.get("Status", {})
            results.append(
                resource(
                    "docker_swarm", "node", item.get("ID", "unknown"),
                    spec.get("Name", item.get("ID", "unknown")),
                    status.get("State", "unknown"),
                    metadata={"availability": spec.get("Availability"), "role": spec.get("Role")},
                )
            )
        for item in get_json(http, base_url, "/services", token).get("items", []):
            spec, status = item.get("Spec", {}), item.get("ServiceStatus", {})
            results.append(
                resource(
                    "docker_swarm", "service", item.get("ID", "unknown"),
                    spec.get("Name", item.get("ID", "unknown")),
                    "healthy" if status.get("RunningTasks", 0) >=
                    spec.get("Mode", {}).get("Replicated", {}).get("Replicas", 1) else "degraded",
                    metadata={
                        "running_tasks": status.get("RunningTasks", 0),
                        "desired_tasks": spec.get("Mode", {}).get("Replicated", {}).get("Replicas", 1),
                    },
                )
            )
        for item in get_json(http, base_url, "/tasks", token).get("items", []):
            results.append(
                resource(
                    "docker_swarm", "task", item.get("ID", "unknown"),
                    item.get("Name", item.get("ID", "unknown")),
                    item.get("Status", {}).get("State", "unknown"),
                    metadata={"service_id": item.get("ServiceID"), "node_id": item.get("NodeID")},
                )
            )
        return results
    finally:
        if own_client:
            http.close()
