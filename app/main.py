from datetime import datetime, timezone
from uuid import UUID, uuid4

from fastapi import Depends, FastAPI, HTTPException, Query, status
from sqlalchemy import Select, func, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db import get_db
from app.models.incident import Incident
from app.schemas.incident import (
    IncidentCreate,
    IncidentListResponse,
    IncidentResponse,
    IncidentStatus,
    IncidentUpdate,
    Severity,
)
from app.settings import settings

app = FastAPI(
    title=settings.app_name,
    version="0.3.0",
    description="Safe-by-default API foundation for the AIOps platform.",
)


@app.get("/health", tags=["health"])
def health() -> dict[str, str]:
    """Return process health; this does not assert database or integration health."""
    return {"status": "ok", "service": settings.app_name}


@app.get("/ready", tags=["health"])
def readiness(db: Session = Depends(get_db)) -> dict[str, str]:
    """Check whether the API can reach its configured database."""
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail="Database unavailable") from exc
    return {"status": "ready", "database": "connected"}


@app.get("/", tags=["root"])
def root() -> dict[str, str]:
    return {"service": settings.app_name, "status": "scaffold", "docs": "/docs"}


@app.post(
    "/incidents",
    response_model=IncidentResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["incidents"],
)
def create_incident(
    payload: IncidentCreate,
    db: Session = Depends(get_db),
) -> Incident:
    now = datetime.now(timezone.utc)
    incident = Incident(
        id=uuid4(),
        source=payload.source,
        title=payload.title,
        description=payload.description,
        severity=payload.severity,
        service=payload.service,
        status="open",
        created_at=now,
        updated_at=now,
    )
    db.add(incident)
    db.commit()
    db.refresh(incident)
    return incident


@app.get("/incidents", response_model=IncidentListResponse, tags=["incidents"])
def list_incidents(
    severity: Severity | None = None,
    incident_status: IncidentStatus | None = Query(default=None, alias="status"),
    service: str | None = Query(default=None, min_length=1, max_length=100),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> IncidentListResponse:
    filters = []
    if severity is not None:
        filters.append(Incident.severity == severity)
    if incident_status is not None:
        filters.append(Incident.status == incident_status)
    if service is not None:
        filters.append(Incident.service == service)

    total = db.scalar(select(func.count()).select_from(Incident).where(*filters)) or 0
    query: Select[tuple[Incident]] = (
        select(Incident)
        .where(*filters)
        .order_by(Incident.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    items = list(db.scalars(query).all())
    return IncidentListResponse(items=items, total=total, limit=limit, offset=offset)


@app.get(
    "/incidents/{incident_id}",
    response_model=IncidentResponse,
    tags=["incidents"],
)
def get_incident(incident_id: UUID, db: Session = Depends(get_db)) -> Incident:
    incident = db.get(Incident, incident_id)
    if incident is None:
        raise HTTPException(status_code=404, detail="Incident not found")
    return incident


@app.patch(
    "/incidents/{incident_id}",
    response_model=IncidentResponse,
    tags=["incidents"],
)
def update_incident(
    incident_id: UUID,
    payload: IncidentUpdate,
    db: Session = Depends(get_db),
) -> Incident:
    incident = db.get(Incident, incident_id)
    if incident is None:
        raise HTTPException(status_code=404, detail="Incident not found")

    changes = payload.model_dump(exclude_unset=True, exclude_none=True)
    if not changes:
        raise HTTPException(status_code=422, detail="At least one field must be provided")

    for field, value in changes.items():
        setattr(incident, field, value)
    incident.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(incident)
    return incident
