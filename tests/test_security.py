from sqlalchemy import select

from app.models.user import User
from conftest import TestingSessionLocal


def register_tenant(client, name, email):
    response = client.post(
        "/auth/register",
        json={
            "tenant_name": name,
            "email": email,
            "password": "AnotherStrongPassword123!",
        },
    )
    assert response.status_code == 201
    login = client.post(
        "/auth/token",
        json={"email": email, "password": "AnotherStrongPassword123!"},
    )
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_auth_me_returns_authenticated_user(client):
    response = client.get("/auth/me")
    assert response.status_code == 200
    assert response.json()["email"] == "admin@example.test"
    assert response.json()["role"] == "admin"


def test_incident_endpoints_reject_missing_or_invalid_token(client):
    missing = client.get("/incidents", headers={"Authorization": ""})
    invalid = client.get("/incidents", headers={"Authorization": "Bearer invalid"})
    assert missing.status_code == 401
    assert invalid.status_code == 401


def test_login_rejects_invalid_password(client):
    response = client.post(
        "/auth/token",
        json={"email": "admin@example.test", "password": "wrong-password"},
    )
    assert response.status_code == 401


def test_registration_is_disabled_when_configuration_disallows_it(client, monkeypatch):
    from app.settings import settings

    monkeypatch.setattr(settings, "allow_registration", False)
    response = client.post(
        "/auth/register",
        json={
            "tenant_name": "Blocked Tenant",
            "email": "blocked@example.test",
            "password": "StrongPassword123!",
        },
    )
    assert response.status_code == 403


def test_tenant_cannot_read_or_update_another_tenants_incident(client):
    created = client.post(
        "/incidents",
        json={
            "source": "test",
            "title": "Private incident",
            "description": "Belongs to the primary tenant.",
            "severity": "high",
            "service": "api",
        },
    )
    assert created.status_code == 201
    incident_id = created.json()["id"]
    other_headers = register_tenant(client, "Other Tenant", "other@example.test")

    listing = client.get("/incidents", headers=other_headers)
    read = client.get(f"/incidents/{incident_id}", headers=other_headers)
    update = client.patch(
        f"/incidents/{incident_id}",
        json={"status": "resolved"},
        headers=other_headers,
    )
    assert listing.status_code == 200
    assert listing.json()["total"] == 0
    assert read.status_code == 404
    assert update.status_code == 404


def test_viewer_can_read_but_cannot_create_or_update_incidents(client):
    with TestingSessionLocal() as db:
        viewer = db.scalar(select(User).where(User.email == "admin@example.test"))
        viewer.role = "viewer"
        db.commit()

    login = client.post(
        "/auth/token",
        json={"email": "admin@example.test", "password": "StrongPassword123!"},
    )
    viewer_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    payload = {
        "source": "test",
        "title": "Viewer write attempt",
        "description": "A viewer should not create incidents.",
        "severity": "low",
        "service": "api",
    }
    create = client.post("/incidents", json=payload, headers=viewer_headers)
    listing = client.get("/incidents", headers=viewer_headers)
    assert create.status_code == 403
    assert listing.status_code == 200


def test_admin_can_create_and_list_users_in_own_tenant(client):
    created = client.post(
        "/users",
        json={
            "email": "operator@example.test",
            "password": "OperatorPassword123!",
            "role": "operator",
        },
    )
    assert created.status_code == 201
    assert created.json()["role"] == "operator"
    users = client.get("/users")
    assert users.status_code == 200
    assert {item["email"] for item in users.json()} == {
        "admin@example.test",
        "operator@example.test",
    }


def test_incident_changes_are_audited_and_tenant_scoped(client):
    created = client.post(
        "/incidents",
        json={
            "source": "test",
            "title": "Audit this incident",
            "description": "Test audit trail.",
            "severity": "medium",
            "service": "api",
        },
    )
    assert created.status_code == 201
    incident_id = created.json()["id"]
    client.patch(f"/incidents/{incident_id}", json={"status": "acknowledged"})
    logs = client.get("/audit-logs")
    assert logs.status_code == 200
    assert [item["action"] for item in logs.json()] == [
        "incident.updated",
        "incident.created",
        "tenant.registered",
    ]
