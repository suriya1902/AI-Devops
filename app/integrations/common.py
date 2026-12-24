import re
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlparse

import httpx

from app.schemas.telemetry import InfrastructureResource

SERVICE_NAME = re.compile(r"^[a-zA-Z0-9_.-]{1,253}$")


def observed_now() -> datetime:
    return datetime.now(UTC)


def validate_base_url(value: str) -> str:
    parsed = urlparse(value)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("Integration endpoint must be an absolute HTTP(S) URL")
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("Integration endpoint must not contain credentials or query data")
    return value.rstrip("/")


def get_json(
    client: httpx.Client, base_url: str, path: str, token: str | None = None
) -> dict[str, Any] | list[Any]:
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    response = client.get(
        f"{validate_base_url(base_url)}{path}",
        headers=headers,
        timeout=httpx.Timeout(8.0, connect=3.0),
    )
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, (dict, list)):
        raise ValueError("Infrastructure API returned an invalid payload")
    return payload


def resource(
    provider: str,
    resource_type: str,
    resource_id: str,
    name: str,
    state: str,
    *,
    region: str | None = None,
    namespace: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> InfrastructureResource:
    return InfrastructureResource(
        provider=provider,
        resource_type=resource_type,
        resource_id=str(resource_id),
        name=str(name or resource_id),
        state=str(state or "unknown").lower(),
        region=region,
        namespace=namespace,
        observed_at=observed_now(),
        metadata=metadata or {},
    )
