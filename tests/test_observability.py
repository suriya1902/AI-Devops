from types import SimpleNamespace

from app.services import observability


def test_metrics_endpoint_requires_authentication(client):
    client.headers.pop("Authorization")
    response = client.get("/observability/metrics")
    assert response.status_code == 401


def test_metrics_endpoint_returns_prometheus_format(client):
    response = client.get("/observability/metrics")
    assert response.status_code == 200
    assert "aiops_http_requests_total" in response.text
    assert "text/plain" in response.headers["content-type"]


def test_loki_logs_query_is_tenant_scoped(client, monkeypatch):
    tenant_id = client.get("/auth/me").json()["tenant_id"]
    captured = {}

    def fake_get(url, params, timeout):
        captured["url"] = url
        captured["params"] = params
        captured["timeout"] = timeout
        return SimpleNamespace(
            raise_for_status=lambda: None,
            json=lambda: {
                "status": "success",
                "data": {
                    "result": [
                        {
                            "stream": {"tenant_id": tenant_id, "service": "api"},
                            "values": [["123456789", "request completed"]],
                        }
                    ]
                },
            },
        )

    monkeypatch.setattr(observability.httpx, "get", fake_get)
    response = client.get("/observability/logs?service=api&since_minutes=15&limit=20")
    assert response.status_code == 200
    assert response.json()["count"] == 1
    assert response.json()["items"][0]["line"] == "request completed"
    assert f'tenant_id="{tenant_id}"' in captured["params"]["query"]
    assert 'service="api"' in captured["params"]["query"]
    assert captured["timeout"].connect == 2.0


def test_loki_service_label_validation(client):
    response = client.get("/observability/logs?service=api%22%7D%20%7C%3D%20%22x")
    assert response.status_code == 422


def test_loki_upstream_failure_returns_502(client, monkeypatch):
    def failed_get(*args, **kwargs):
        raise observability.httpx.ConnectError("unavailable")

    monkeypatch.setattr(observability.httpx, "get", failed_get)
    response = client.get("/observability/logs?service=api")
    assert response.status_code == 502
