from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import delete

from app.config import Settings
from app.models import Link


@pytest.fixture
def integration_client() -> Generator[tuple[TestClient, list[str]], None, None]:
    try:
        Settings()
    except ValidationError:
        pytest.skip("Set DATABASE_URL and REDIS_URL for integration tests")

    from app.cache import get_redis, rate_limit_key
    from app.db import get_engine
    from app.main import app

    created_codes: list[str] = []
    redis_client = get_redis()
    limiter_key = rate_limit_key("testclient")
    redis_client.delete(limiter_key)

    try:
        with TestClient(app) as client:
            yield client, created_codes
    finally:
        with get_engine().begin() as connection:
            if created_codes:
                connection.execute(
                    delete(Link).where(Link.short_code.in_(created_codes))
                )
        if created_codes:
            redis_client.delete(*(f"link:{code}" for code in created_codes))
        redis_client.delete(limiter_key)
        redis_client.close()
