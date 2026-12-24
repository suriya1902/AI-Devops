import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.main import app
from app.models import AuditLog, Incident, Tenant, User  # noqa: F401
from app.settings import settings

test_engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(bind=test_engine, autoflush=False, expire_on_commit=False)


@pytest.fixture()
def session_factory():
    return TestingSessionLocal


@pytest.fixture()
def client(monkeypatch):
    Base.metadata.create_all(bind=test_engine)
    monkeypatch.setattr(settings, "allow_registration", True)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        registration = test_client.post(
            "/auth/register",
            json={
                "tenant_name": "Primary Test Tenant",
                "email": "admin@example.test",
                "password": "StrongPassword123!",
            },
        )
        assert registration.status_code == 201
        token_response = test_client.post(
            "/auth/token",
            json={"email": "admin@example.test", "password": "StrongPassword123!"},
        )
        assert token_response.status_code == 200
        test_client.headers.update(
            {"Authorization": f"Bearer {token_response.json()['access_token']}"}
        )
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=test_engine)
