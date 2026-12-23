from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_returns_ok() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_root_identifies_scaffold() -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["status"] == "scaffold"


def test_create_and_get_incident() -> None:
    payload = {
        "source": "prometheus",
        "title": "High CPU utilization",
        "description": "CPU utilization exceeded 90% on the application server.",
        "severity": "high",
        "service": "order-service",
    }

    create_response = client.post("/incidents", json=payload)
    assert create_response.status_code == 201

    incident = create_response.json()
    assert incident["source"] == "prometheus"
    assert incident["severity"] == "high"
    assert incident["status"] == "open"
    assert incident["service"] == "order-service"

    get_response = client.get(f"/incidents/{incident['id']}")
    assert get_response.status_code == 200
    assert get_response.json()["id"] == incident["id"]


def test_list_incidents_returns_created_incident() -> None:
    payload = {
        "source": "prometheus",
        "title": "High memory utilization",
        "description": "Memory utilization exceeded 85% on the application server.",
        "severity": "medium",
        "service": "inventory-service",
    }

    create_response = client.post("/incidents", json=payload)
    assert create_response.status_code == 201
    incident_id = create_response.json()["id"]

    list_response = client.get("/incidents")
    assert list_response.status_code == 200

    listed_ids = [incident["id"] for incident in list_response.json()]
    assert incident_id in listed_ids


def test_get_unknown_incident_returns_404() -> None:
    response = client.get("/incidents/00000000-0000-0000-0000-000000000001")
    assert response.status_code == 404


def test_create_incident_rejects_invalid_severity() -> None:
    payload = {
        "source": "prometheus",
        "title": "High CPU utilization",
        "description": "CPU utilization exceeded 90%.",
        "severity": "urgent",
        "service": "order-service",
    }
    response = client.post("/incidents", json=payload)
    assert response.status_code == 422
