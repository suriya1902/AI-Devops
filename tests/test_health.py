def test_health_returns_ok(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_root_identifies_scaffold(client):
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["status"] == "scaffold"
