import time
from datetime import UTC, datetime
from uuid import UUID, uuid4

import httpx
from fastapi import Depends, FastAPI, HTTPException, Query, status
from fastapi.responses import Response
from sqlalchemy import Select, func, select, text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.db import get_db
from app.integrations.catalog import PROVIDER_CATALOG
from app.dependencies import get_current_user, require_roles
from app.models.audit_log import AuditLog
from app.models.incident import Incident
from app.models.tenant import Tenant
from app.models.user import User
from app.observability_metrics import (
    HTTP_REQUEST_DURATION,
    HTTP_REQUESTS,
    render_metrics,
)
from app.schemas.audit import AuditLogResponse
from app.schemas.auth import (
    LoginRequest,
    RegistrationRequest,
    TokenResponse,
    UserCreate,
    UserResponse,
)
from app.schemas.incident import (
    IncidentCreate,
    IncidentListResponse,
    IncidentResponse,
    IncidentStatus,
    IncidentUpdate,
    Severity,
)
from app.security import create_access_token, hash_password, verify_password
from app.services.audit import record_audit_event
from app.services.observability import query_loki_logs
from app.settings import settings

app = FastAPI(
    title=settings.app_name,
    version="0.5.0",
    description="Tenant-aware AIOps incident management and observability API.",
)


@app.middleware("http")
async def observe_http_requests(request, call_next):
    started = time.perf_counter()
    status_code = 500
    try:
        response = await call_next(request)
        status_code = response.status_code
        return response
    finally:
        route = request.scope.get("route")
        route_path = getattr(route, "path", "unmatched")
        labels = (request.method, route_path)
        HTTP_REQUESTS.labels(*labels, str(status_code)).inc()
        HTTP_REQUEST_DURATION.labels(*labels).observe(time.perf_counter() - started)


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


@app.get("/observability/metrics", tags=["observability"])
def application_metrics(
    user: User = Depends(require_roles("admin", "operator")),
) -> Response:
    """Expose bounded-cardinality application metrics in Prometheus format."""
    del user
    payload, content_type = render_metrics()
    return Response(content=payload, media_type=content_type)


@app.get("/observability/logs", tags=["observability"])
def application_logs(
    service: str = Query(
        min_length=1,
        max_length=100,
        pattern=r"^[a-zA-Z0-9_.-]+$",
    ),
    since_minutes: int = Query(default=60, ge=1, le=1440),
    limit: int = Query(default=100, ge=1, le=500),
    user: User = Depends(require_roles("admin", "operator")),
) -> dict:
    """Return only Loki streams tagged with the authenticated tenant ID."""
    try:
        logs = query_loki_logs(user.tenant_id, service, since_minutes, limit)
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail="Log backend unavailable") from exc
    except (ValueError, TypeError, KeyError) as exc:
        raise HTTPException(
            status_code=502, detail="Log backend returned an invalid response"
        ) from exc
    return {"items": logs, "count": len(logs)}


@app.get("/integrations/providers", tags=["integrations"])
def integration_providers(
    user: User = Depends(require_roles("admin", "operator")),
) -> dict:
    """List supported adapter capabilities without exposing connection credentials."""
    del user
    return {"providers": PROVIDER_CATALOG}


@app.get("/", tags=["root"])
def root() -> dict[str, str]:
    return {"service": settings.app_name, "status": "scaffold", "docs": "/docs"}


@app.post(
    "/auth/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["authentication"],
)
def register_tenant_admin(
    payload: RegistrationRequest,
    db: Session = Depends(get_db),
) -> User:
    """Create a tenant and its first administrator when controlled signup is enabled."""
    if not settings.allow_registration:
        raise HTTPException(status_code=403, detail="Tenant registration is disabled")
    email = payload.email.strip().lower()
    if db.scalar(select(User.id).where(User.email == email)) is not None:
        raise HTTPException(status_code=409, detail="Email is already registered")

    now = datetime.now(UTC)
    tenant = Tenant(id=uuid4(), name=payload.tenant_name.strip(), created_at=now)
    user = User(
        id=uuid4(),
        tenant_id=tenant.id,
        email=email,
        password_hash=hash_password(payload.password),
        role="admin",
        is_active=True,
        created_at=now,
    )
    db.add_all([tenant, user])
    record_audit_event(db, user, "tenant.registered", "tenant", str(tenant.id))
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Email is already registered") from exc
    db.refresh(user)
    return user


@app.post("/auth/token", response_model=TokenResponse, tags=["authentication"])
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    email = payload.email.strip().lower()
    user = db.scalar(select(User).where(User.email == email))
    valid_password = user is not None and verify_password(
        payload.password, user.password_hash
    )
    if user is None or not user.is_active or not valid_password:
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token = create_access_token(user.id, user.tenant_id, user.role)
    return TokenResponse(
        access_token=token,
        expires_in=settings.access_token_expire_minutes * 60,
    )


@app.get("/auth/me", response_model=UserResponse, tags=["authentication"])
def who_am_i(user: User = Depends(get_current_user)) -> User:
    return user


@app.post("/users", response_model=UserResponse, status_code=201, tags=["users"])
def create_tenant_user(
    payload: UserCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("admin")),
) -> User:
    email = payload.email.strip().lower()
    if db.scalar(select(User.id).where(User.email == email)) is not None:
        raise HTTPException(status_code=409, detail="Email is already registered")
    user = User(
        id=uuid4(),
        tenant_id=actor.tenant_id,
        email=email,
        password_hash=hash_password(payload.password),
        role=payload.role,
        is_active=True,
        created_at=datetime.now(UTC),
    )
    db.add(user)
    record_audit_event(db, actor, "user.created", "user", str(user.id), {"role": user.role})
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Email is already registered") from exc
    db.refresh(user)
    return user


@app.get("/users", response_model=list[UserResponse], tags=["users"])
def list_tenant_users(
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("admin")),
) -> list[User]:
    return list(
        db.scalars(
            select(User).where(User.tenant_id == actor.tenant_id).order_by(User.created_at)
        ).all()
    )


@app.post(
    "/incidents",
    response_model=IncidentResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["incidents"],
)
def create_incident(
    payload: IncidentCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("admin", "operator")),
) -> Incident:
    now = datetime.now(UTC)
    incident = Incident(
        id=uuid4(),
        tenant_id=user.tenant_id,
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
    record_audit_event(
        db,
        user,
        "incident.created",
        "incident",
        str(incident.id),
        {"severity": incident.severity, "service": incident.service},
    )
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
    user: User = Depends(get_current_user),
) -> IncidentListResponse:
    filters = [Incident.tenant_id == user.tenant_id]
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
def get_incident(
    incident_id: UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Incident:
    incident = db.scalar(
        select(Incident).where(
            Incident.id == incident_id,
            Incident.tenant_id == user.tenant_id,
        )
    )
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
    user: User = Depends(require_roles("admin", "operator")),
) -> Incident:
    incident = db.scalar(
        select(Incident).where(
            Incident.id == incident_id,
            Incident.tenant_id == user.tenant_id,
        )
    )
    if incident is None:
        raise HTTPException(status_code=404, detail="Incident not found")

    changes = payload.model_dump(exclude_unset=True, exclude_none=True)
    if not changes:
        raise HTTPException(status_code=422, detail="At least one field must be provided")

    for field, value in changes.items():
        setattr(incident, field, value)
    incident.updated_at = datetime.now(UTC)
    record_audit_event(
        db,
        user,
        "incident.updated",
        "incident",
        str(incident.id),
        {"changed_fields": sorted(changes)},
    )
    db.commit()
    db.refresh(incident)
    return incident


@app.get("/audit-logs", response_model=list[AuditLogResponse], tags=["audit"])
def list_audit_logs(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("admin", "operator")),
) -> list[AuditLog]:
    query: Select[tuple[AuditLog]] = (
        select(AuditLog)
        .where(AuditLog.tenant_id == user.tenant_id)
        .order_by(AuditLog.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(db.scalars(query).all())
