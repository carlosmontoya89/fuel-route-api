from django.test import Client


def test_health_endpoint():
    response = Client().get("/healthz")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"

