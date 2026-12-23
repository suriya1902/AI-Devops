from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class IncidentCreate(BaseModel):
    source: str = Field(min_length=1, max_length=100)
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=1, max_length=2000)
    severity: Literal["low", "medium", "high", "critical"]
    service: str = Field(min_length=1, max_length=100)


class IncidentResponse(BaseModel):
    id: UUID
    source: str
    title: str
    description: str
    severity: Literal["low", "medium", "high", "critical"]
    service: str
    status: Literal["open"]
    created_at: datetime
