from datetime import datetime, timezone
from uuid import UUID, uuid4

from fastapi import FastAPI, HTTPException, status

from app.schemas.incident import IncidentCreate, IncidentResponse
from app.settings import settings

app = FastAPI(
    title=settings.app_name,
    version="0.2.0",
    description="Safe-by-default API foundation for the AIOps platform.",
)

# Temporary in-memory storage for local development.
# Replace this with persistent storage before production use.
incidents: dict[UUID, IncidentResponse] = {}


@app.get("/health", tags=["health"])
async def health() -> dict[str, str]:
    """Return process health; this does not assert dependency or integration health."""
    return {"status": "ok", "service": settings.app_name}


@app.get("/", tags=["root"])
async def root() -> dict[str, str]:
    return {"service": settings.app_name, "status": "scaffold", "docs": "/docs"}


@app.post(
    "/incidents",
    response_model=IncidentResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["incidents"],
)
async def create_incident(payload: IncidentCreate) -> IncidentResponse:
    incident = IncidentResponse(
        id=uuid4(),
        source=payload.source,
        title=payload.title,
        description=payload.description,
        severity=payload.severity,
        service=payload.service,
        status="open",
        created_at=datetime.now(timezone.utc),
    )
    incidents[incident.id] = incident
    return incident


@app.get(
    "/incidents",
    response_model=list[IncidentResponse],
    tags=["incidents"],
)
async def list_incidents() -> list[IncidentResponse]:
    """Return all incidents, newest first."""
    return sorted(
        incidents.values(),
        key=lambda incident: incident.created_at,
        reverse=True,
    )


@app.get(
    "/incidents/{incident_id}",
    response_model=IncidentResponse,
    tags=["incidents"],
)
async def get_incident(incident_id: UUID) -> IncidentResponse:
    incident = incidents.get(incident_id)
    if incident is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Incident not found",
        )
    return incident
