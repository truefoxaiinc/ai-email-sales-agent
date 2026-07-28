from fastapi import APIRouter

from app.core.redis import redis_client
from app.db.session import engine
from app.schemas.system import SystemStatus
from app.services.system import get_system_status

router = APIRouter(prefix="/system", tags=["system"])


@router.get("/status", response_model=SystemStatus)
async def system_status() -> SystemStatus:
    return await get_system_status(engine, redis_client)
