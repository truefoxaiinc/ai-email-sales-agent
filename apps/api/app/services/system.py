import asyncio
import logging

from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from app.schemas.system import ConnectionStatus, SystemStatus

logger = logging.getLogger(__name__)


async def _database_status(engine: AsyncEngine) -> ConnectionStatus:
    try:
        async with asyncio.timeout(3):
            async with engine.connect() as connection:
                await connection.execute(text("SELECT 1"))
        return "connected"
    except Exception:
        logger.warning("Database health check failed", exc_info=True)
        return "disconnected"


async def _redis_status(client: Redis) -> ConnectionStatus:
    try:
        async with asyncio.timeout(3):
            await client.ping()
        return "connected"
    except Exception:
        logger.warning("Redis health check failed", exc_info=True)
        return "disconnected"


async def get_system_status(engine: AsyncEngine, redis: Redis) -> SystemStatus:
    database, redis_status = await asyncio.gather(
        _database_status(engine),
        _redis_status(redis),
    )
    return SystemStatus(database=database, redis=redis_status)
