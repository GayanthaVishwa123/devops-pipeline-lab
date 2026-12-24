import pytest
from fastapi.testclient import TestClient

from tests.conftest import FakeRedis


@pytest.fixture
def ready_services(monkeypatch: pytest.MonkeyPatch) -> None:
    from app import main

    monkeypatch.setattr(main, "check_postgres", lambda: None)
    monkeypatch.setattr(main, "check_redis", lambda: None)


def test_health_live_does_not_require_services(
    unit_client: tuple[TestClient, FakeRedis],
) -> None:
    client, _ = unit_client

    response = client.get("/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "alive"}


def test_health_ready_reports_both_services_ok(
    unit_client: tuple[TestClient, FakeRedis],
    ready_services: None,
) -> None:
    client, _ = unit_client

    response = client.get("/health/ready")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "postgres": "ok",
        "redis": "ok",
    }


def test_health_ready_returns_503_when_a_dependency_fails(
    unit_client: tuple[TestClient, FakeRedis],
    ready_services: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app import main

    def fail_redis() -> None:
        raise OSError("Redis unavailable")

    monkeypatch.setattr(main, "check_redis", fail_redis)
    client, _ = unit_client

    response = client.get("/health/ready")

    assert response.status_code == 503
    assert response.json() == {
        "status": "not_ready",
        "postgres": "ok",
        "redis": "error",
    }
