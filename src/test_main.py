import pytest
from fastapi.testclient import TestClient

from main import app

client = TestClient(app)


def test_read_root_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("APP_VERSION", raising=False)
    monkeypatch.delenv("ENVIRONMENT", raising=False)

    response = client.get("/")

    assert response.status_code == 200
    assert response.json() == {
        "app": "devops-pipeline-lab",
        "status": "running",
        "version": "dev",
        "environment": "local",
    }


def test_read_root_env_overrides(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_VERSION", "1.0.0")
    monkeypatch.setenv("ENVIRONMENT", "staging")

    response = client.get("/")

    assert response.status_code == 200
    assert response.json() == {
        "app": "devops-pipeline-lab",
        "status": "running",
        "version": "1.0.0",
        "environment": "staging",
    }


def test_health_check() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
