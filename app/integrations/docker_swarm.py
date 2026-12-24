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
        nodes = get_json(http, base_url, "/nodes", token)
        services = get_json(http, base_url, "/services", token)
        tasks = get_json(http, base_url, "/tasks", token)
        if not all(isinstance(items, list) for items in (nodes, services, tasks)):
            raise ValueError("Docker API returned an unexpected inventory shape")

        for item in nodes:
            spec, status = item.get("Spec", {}), item.get("Status", {})
            results.append(
                resource(
                    "docker_swarm", "node", item.get("ID", "unknown"),
                    spec.get("Name", item.get("ID", "unknown")),
                    status.get("State", "unknown"),
                    metadata={"availability": spec.get("Availability"), "role": spec.get("Role")},
                )
            )
        for item in services:
            spec, status = item.get("Spec", {}), item.get("ServiceStatus", {})
            desired = spec.get("Mode", {}).get("Replicated", {}).get("Replicas", 1)
            running = status.get("RunningTasks", 0)
            results.append(
                resource(
                    "docker_swarm", "service", item.get("ID", "unknown"),
                    spec.get("Name", item.get("ID", "unknown")),
                    "healthy" if running >= desired else "degraded",
                    metadata={"running_tasks": running, "desired_tasks": desired},
                )
            )
        for item in tasks:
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
