from redis.asyncio import Redis

from app.core.config import get_settings

settings = get_settings()
redis_client: Redis = Redis.from_url(
    str(settings.redis_url),
    encoding="utf-8",
    decode_responses=True,
)
