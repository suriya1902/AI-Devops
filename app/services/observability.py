import json
import time
from typing import Any
from uuid import UUID

import httpx

from app.settings import settings


def query_loki_logs(
    tenant_id: UUID, service: str, since_minutes: int, limit: int
) -> list[dict[str, Any]]:
    """Fetch logs using a server-built tenant-scoped LogQL selector."""
    selector = (
        f'{{tenant_id={json.dumps(str(tenant_id))},'
        f'service={json.dumps(service)}}}'
    )
    params = {
        "query": selector,
        "start": str(time.time_ns() - since_minutes * 60 * 1_000_000_000),
        "limit": str(limit),
        "direction": "backward",
    }
    response = httpx.get(
        f"{settings.loki_url.rstrip('/')}/loki/api/v1/query_range",
        params=params,
        timeout=httpx.Timeout(5.0, connect=2.0),
    )
    response.raise_for_status()
    payload = response.json()
    if payload.get("status") != "success":
        raise ValueError("Loki returned an unsuccessful response")

    logs: list[dict[str, Any]] = []
    for stream in payload.get("data", {}).get("result", []):
        labels = stream.get("stream", {})
        for timestamp, line in stream.get("values", []):
            logs.append({"timestamp": timestamp, "line": line, "labels": labels})
    return logs[:limit]
