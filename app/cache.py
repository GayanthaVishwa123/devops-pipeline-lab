from functools import lru_cache

from redis import Redis

from app.config import get_settings


@lru_cache
def get_redis() -> Redis:
    return Redis.from_url(
        get_settings().redis_url,
        decode_responses=True,
        socket_connect_timeout=1,
        socket_timeout=1,
    )


def link_cache_key(short_code: str) -> str:
    return f"link:{short_code}"


def rate_limit_key(client_ip: str) -> str:
    return f"rate_limit:{client_ip}"
