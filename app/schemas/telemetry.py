from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

Provider = Literal["kubernetes", "docker_swarm", "aws", "azure"]


class InfrastructureResource(BaseModel):
    """Provider-neutral inventory record; metadata must contain no credentials."""

    model_config = ConfigDict(extra="forbid")

    provider: Provider
    resource_type: str = Field(min_length=1, max_length=80)
    resource_id: str = Field(min_length=1, max_length=255)
    name: str = Field(min_length=1, max_length=255)
    state: str = Field(min_length=1, max_length=80)
    region: str | None = Field(default=None, max_length=100)
    namespace: str | None = Field(default=None, max_length=255)
    observed_at: datetime
    metadata: dict[str, Any] = Field(default_factory=dict)


class InfrastructureInventory(BaseModel):
    provider: Provider
    resources: list[InfrastructureResource]
    count: int
    observed_at: datetime
    tenant_id: UUID | None = None
