import time
from collections.abc import Callable

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from redis import Redis
from redis.exceptions import RedisError
from sqlalchemy import select, text, update
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.cache import get_redis, link_cache_key, rate_limit_key
from app.config import get_settings
from app.db import get_db, get_engine
from app.logging_config import configure_logging
from app.models import Link
from app.schemas import LinkCreate, LinkResponse, LinkStats
from app.shortcodes import generate_short_code

logger = configure_logging(get_settings().log_level)
app = FastAPI(title="shorty-ops")


@app.middleware("http")
async def log_request(request: Request, call_next: Callable) -> Response:
    start = time.perf_counter()
    status_code = 500
    try:
        response = await call_next(request)
        status_code = response.status_code
        return response
    finally:
        logger.info(
            "request completed",
            extra={
                "method": request.method,
                "path": request.url.path,
                "status_code": status_code,
                "latency_ms": round((time.perf_counter() - start) * 1000, 2),
            },
        )


def enforce_rate_limit(client: Redis, client_ip: str, limit: int) -> None:
    key = rate_limit_key(client_ip)
    count = client.incr(key)
    if count == 1:
        client.expire(key, 60)

    if count > limit:
        retry_after = client.ttl(key)
        if retry_after < 0:
            client.expire(key, 60)
            retry_after = 60
        raise HTTPException(
            status_code=429,
            detail="Rate limit exceeded",
            headers={"Retry-After": str(max(retry_after, 1))},
        )


def check_postgres() -> None:
    with get_engine().connect() as connection:
        connection.execute(text("SELECT 1"))


def check_redis() -> None:
    get_redis().ping()


@app.post("/links", response_model=LinkResponse, status_code=201)
def create_link(
    payload: LinkCreate,
    request: Request,
    db: Session = Depends(get_db),
    redis_client: Redis = Depends(get_redis),
) -> Link:
    client_ip = request.client.host if request.client else "unknown"
    enforce_rate_limit(redis_client, client_ip, get_settings().rate_limit_per_min)

    for _ in range(5):
        link = Link(short_code=generate_short_code(), target_url=payload.target_url)
        db.add(link)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            continue
        db.refresh(link)
        return link

    raise HTTPException(
        status_code=503, detail="Unable to generate a unique short code"
    )


@app.get("/{short_code}")
def redirect_link(
    short_code: str,
    db: Session = Depends(get_db),
    redis_client: Redis = Depends(get_redis),
) -> RedirectResponse:
    cache_key = link_cache_key(short_code)
    target_url = redis_client.get(cache_key)
    cache_status = "HIT"

    if target_url is None:
        link = db.scalar(select(Link).where(Link.short_code == short_code))
        if link is None:
            raise HTTPException(status_code=404, detail="Link not found")
        target_url = link.target_url
        redis_client.set(cache_key, target_url, ex=get_settings().cache_ttl_seconds)
        cache_status = "MISS"

    updated_code = db.execute(
        update(Link)
        .where(Link.short_code == short_code)
        .values(click_count=Link.click_count + 1)
        .returning(Link.short_code)
    ).scalar_one_or_none()
    if updated_code is None:
        db.rollback()
        raise HTTPException(status_code=404, detail="Link not found")
    db.commit()

    redirect_response = RedirectResponse(url=target_url, status_code=307)
    redirect_response.headers["X-Cache"] = cache_status
    return redirect_response


@app.get("/links/{short_code}/stats", response_model=LinkStats)
def get_link_stats(short_code: str, db: Session = Depends(get_db)) -> Link:
    link = db.scalar(select(Link).where(Link.short_code == short_code))
    if link is None:
        raise HTTPException(status_code=404, detail="Link not found")
    return link


@app.delete("/links/{short_code}", status_code=204)
def delete_link(
    short_code: str,
    db: Session = Depends(get_db),
    redis_client: Redis = Depends(get_redis),
) -> Response:
    link = db.scalar(select(Link).where(Link.short_code == short_code))
    if link is None:
        raise HTTPException(status_code=404, detail="Link not found")
    db.delete(link)
    db.commit()
    redis_client.delete(link_cache_key(short_code))
    return Response(status_code=204)


@app.get("/health/live")
def health_live() -> dict[str, str]:
    return {"status": "alive"}


@app.get("/health/ready")
def health_ready(response: Response) -> dict[str, str]:
    component_checks = {
        "postgres": (check_postgres, (SQLAlchemyError, OSError, TimeoutError)),
        "redis": (check_redis, (RedisError, OSError, TimeoutError)),
    }
    statuses: dict[str, str] = {}
    for component, (check, errors) in component_checks.items():
        try:
            check()
        except errors:
            statuses[component] = "error"
        else:
            statuses[component] = "ok"

    is_ready = all(status == "ok" for status in statuses.values())
    response.status_code = 200 if is_ready else 503
    return {"status": "ready" if is_ready else "not_ready", **statuses}
