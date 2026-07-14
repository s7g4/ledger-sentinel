from app.core.config import settings


def test_protected_routes_are_open_by_default(client, db_session):
    # settings.API_KEY is unset in tests (matching the project default), so
    # no header should be required.
    response = client.get("/jobs")
    assert response.status_code == 200


def test_protected_route_rejects_missing_key_when_configured(client, monkeypatch):
    monkeypatch.setattr(settings, "API_KEY", "secret-key")
    response = client.get("/jobs")
    assert response.status_code == 401


def test_protected_route_rejects_wrong_key_when_configured(client, monkeypatch):
    monkeypatch.setattr(settings, "API_KEY", "secret-key")
    response = client.get("/jobs", headers={"X-API-Key": "wrong-key"})
    assert response.status_code == 401


def test_protected_route_accepts_correct_key(client, monkeypatch):
    monkeypatch.setattr(settings, "API_KEY", "secret-key")
    response = client.get("/jobs", headers={"X-API-Key": "secret-key"})
    assert response.status_code == 200


def test_health_check_stays_open_regardless_of_api_key(client, monkeypatch):
    monkeypatch.setattr(settings, "API_KEY", "secret-key")
    response = client.get("/health")
    assert response.status_code == 200
