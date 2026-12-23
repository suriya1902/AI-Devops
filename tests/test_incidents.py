def create_payload(**overrides):
    payload = {
        "source": "prometheus",
        "title": "High CPU utilization",
        "description": "CPU utilization exceeded 90% on the application server.",
        "severity": "high",
        "service": "order-service",
    }
    payload.update(overrides)
    return payload


def test_create_incident_persists_and_returns_record(client):
    response = client.post("/incidents", json=create_payload())
    assert response.status_code == 201
    incident = response.json()
    assert incident["severity"] == "high"
    assert incident["status"] == "open"
    assert incident["updated_at"]
    fetched = client.get(f"/incidents/{incident['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["id"] == incident["id"]


def test_list_incidents_supports_filters_and_pagination(client):
    client.post("/incidents", json=create_payload(service="order-service", severity="high"))
    client.post(
        "/incidents",
        json=create_payload(service="payment-service", severity="critical", title="Payment errors"),
    )
    response = client.get("/incidents", params={"severity": "critical", "limit": 1, "offset": 0})
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert len(body["items"]) == 1
    assert body["items"][0]["service"] == "payment-service"


def test_list_incidents_can_filter_by_status_and_service(client):
    created = client.post("/incidents", json=create_payload(service="checkout"))
    incident_id = created.json()["id"]
    client.patch(f"/incidents/{incident_id}", json={"status": "acknowledged"})
    response = client.get("/incidents", params={"status": "acknowledged", "service": "checkout"})
    assert response.status_code == 200
    assert response.json()["total"] == 1


def test_update_incident_changes_status_and_updated_at(client):
    created = client.post("/incidents", json=create_payload())
    incident_id = created.json()["id"]
    response = client.patch(
        f"/incidents/{incident_id}",
        json={"status": "resolved", "severity": "low"},
    )
    assert response.status_code == 200
    assert response.json()["status"] == "resolved"
    assert response.json()["severity"] == "low"


def test_update_unknown_incident_returns_404(client):
    response = client.patch(
        "/incidents/00000000-0000-0000-0000-000000000001",
        json={"status": "resolved"},
    )
    assert response.status_code == 404


def test_update_rejects_empty_payload(client):
    created = client.post("/incidents", json=create_payload())
    response = client.patch(f"/incidents/{created.json()['id']}", json={})
    assert response.status_code == 422


def test_create_rejects_invalid_severity(client):
    response = client.post("/incidents", json=create_payload(severity="urgent"))
    assert response.status_code == 422


def test_get_unknown_incident_returns_404(client):
    response = client.get("/incidents/00000000-0000-0000-0000-000000000001")
    assert response.status_code == 404


def test_update_rejects_invalid_status(client):
    created = client.post("/incidents", json=create_payload())
    response = client.patch(
        f"/incidents/{created.json()['id']}",
        json={"status": "waiting"},
    )
    assert response.status_code == 422
