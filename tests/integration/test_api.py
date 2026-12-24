import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.cache import get_redis, rate_limit_key
from app.config import get_settings
from app.db import get_engine
from app.models import Link

pytestmark = pytest.mark.integration


def test_create_redirect_stats_and_click_count(
    integration_client: tuple[TestClient, list[str]],
) -> None:
    client, created_codes = integration_client
    created = client.post("/links", json={"target_url": "https://example.com/page"})
    assert created.status_code == 201
    short_code = created.json()["short_code"]
    created_codes.append(short_code)

    miss = client.get(f"/{short_code}", follow_redirects=False)
    hit = client.get(f"/{short_code}", follow_redirects=False)

    assert miss.status_code == hit.status_code == 307
    assert miss.headers["x-cache"] == "MISS"
    assert hit.headers["x-cache"] == "HIT"
    with Session(get_engine()) as session:
        link = session.scalar(select(Link).where(Link.short_code == short_code))
        assert link is not None
        assert link.click_count == 2


def test_delete_invalidates_redis_cache(
    integration_client: tuple[TestClient, list[str]],
) -> None:
    client, created_codes = integration_client
    created = client.post("/links", json={"target_url": "https://example.com"})
    short_code = created.json()["short_code"]
    created_codes.append(short_code)
    client.get(f"/{short_code}", follow_redirects=False)

    deleted = client.delete(f"/links/{short_code}")

    assert deleted.status_code == 204
    assert get_redis().get(f"link:{short_code}") is None
    assert client.get(f"/{short_code}", follow_redirects=False).status_code == 404


def test_rate_limit_returns_retry_after(
    integration_client: tuple[TestClient, list[str]],
) -> None:
    client, created_codes = integration_client
    client_ip = "testclient"
    get_redis().delete(rate_limit_key(client_ip))
    limit = get_settings().rate_limit_per_min

    for _ in range(limit):
        response = client.post("/links", json={"target_url": "https://example.com"})
        assert response.status_code == 201
        created_codes.append(response.json()["short_code"])

    limited = client.post("/links", json={"target_url": "https://example.com"})

    assert limited.status_code == 429
    assert int(limited.headers["retry-after"]) > 0


def test_ready_reports_live_services(
    integration_client: tuple[TestClient, list[str]],
) -> None:
    client, _ = integration_client

    response = client.get("/health/ready")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "postgres": "ok",
        "redis": "ok",
    }
