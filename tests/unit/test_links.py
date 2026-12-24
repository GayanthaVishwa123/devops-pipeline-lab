from fastapi.testclient import TestClient

from tests.conftest import FakeRedis


def test_create_redirect_cache_hit_and_stats(
    unit_client: tuple[TestClient, FakeRedis],
) -> None:
    client, _ = unit_client
    created = client.post("/links", json={"target_url": "https://example.com/path"})

    assert created.status_code == 201
    short_code = created.json()["short_code"]
    assert len(short_code) == 7

    first_redirect = client.get(f"/{short_code}", follow_redirects=False)
    second_redirect = client.get(f"/{short_code}", follow_redirects=False)

    assert first_redirect.status_code == 307
    assert first_redirect.headers["x-cache"] == "MISS"
    assert second_redirect.headers["x-cache"] == "HIT"
    stats = client.get(f"/links/{short_code}/stats")
    assert stats.json()["click_count"] == 2


def test_create_rejects_invalid_url(
    unit_client: tuple[TestClient, FakeRedis],
) -> None:
    client, _ = unit_client

    response = client.post("/links", json={"target_url": "ftp://example.com"})

    assert response.status_code == 422


def test_delete_removes_link_and_cache(
    unit_client: tuple[TestClient, FakeRedis],
) -> None:
    client, redis_client = unit_client
    created = client.post("/links", json={"target_url": "https://example.com"})
    short_code = created.json()["short_code"]
    client.get(f"/{short_code}", follow_redirects=False)

    deleted = client.delete(f"/links/{short_code}")

    assert deleted.status_code == 204
    assert redis_client.get(f"link:{short_code}") is None
    assert client.get(f"/{short_code}", follow_redirects=False).status_code == 404


def test_create_enforces_rate_limit(
    unit_client: tuple[TestClient, FakeRedis],
) -> None:
    client, _ = unit_client
    for _ in range(60):
        assert (
            client.post(
                "/links", json={"target_url": "https://example.com"}
            ).status_code
            == 201
        )

    limited = client.post("/links", json={"target_url": "https://example.com"})

    assert limited.status_code == 429
    assert limited.headers["retry-after"]
