from app.config import Settings
from app.db import get_redis


async def test_health(new_client):
    client = new_client()
    assert (await client.get("/health/live")).json()["data"] == "ok"
    ready = await client.get("/health/ready")
    assert ready.json()["data"] == {"postgres": "ok", "mongodb": "ok", "redis": "ok"}


async def test_cors_allows_only_our_site(new_client):
    client = new_client()
    ask = {"Access-Control-Request-Method": "GET"}
    good = await client.options(
        "/api/v1/medicines", headers={**ask, "Origin": "http://localhost:3000"}
    )
    bad = await client.options(
        "/api/v1/medicines", headers={**ask, "Origin": "https://evil.example"}
    )
    assert good.headers["access-control-allow-origin"] == "http://localhost:3000"
    assert "access-control-allow-origin" not in bad.headers


async def test_the_app_still_works_when_redis_is_down(sign_up, monkeypatch):
    from redis.exceptions import ConnectionError as RedisConnectionError

    person = await sign_up()

    def broken(*_args, **_options):
        raise RedisConnectionError("down")

    monkeypatch.setattr(type(get_redis()), "pipeline", broken)
    monkeypatch.setattr(type(get_redis()), "get", broken)
    await person.call("GET", "/medicines")


def test_neon_url_is_made_ready_for_asyncpg():
    url = "postgresql://me:p%40ss@ep-x-pooler.neon.tech/db?sslmode=require&channel_binding=require"
    settings = Settings(database_url=url, jwt_secret="x" * 32, cron_secret="y" * 32)
    assert settings.async_database_url == (
        "postgresql+asyncpg://me:p%40ss@ep-x-pooler.neon.tech/db"
    )
    assert settings.database_needs_tls
