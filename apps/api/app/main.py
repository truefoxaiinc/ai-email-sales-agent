import logging
import os
from pathlib import Path
from contextlib import asynccontextmanager
from collections.abc import AsyncIterator

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.exceptions import register_error_handlers
from app.core.logging import configure_logging
from app.core.redis import redis_client
from app.db.session import engine
from app.core.middleware import RateLimitMiddleware, SecurityHeadersMiddleware
from sqlalchemy import text

settings = get_settings()
configure_logging(settings.debug)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    logger.info("API starting", extra={"environment": settings.app_env})
    storage_path = Path(settings.quotation_storage_path).resolve()
    storage_path.mkdir(parents=True, exist_ok=True)
    if not os.access(storage_path, os.W_OK):
        raise RuntimeError("Quotation storage path is not writable")
    knowledge_path = Path(settings.knowledge_storage_path).resolve()
    knowledge_path.mkdir(parents=True, exist_ok=True)
    if not os.access(knowledge_path, os.W_OK):
        raise RuntimeError("Knowledge storage path is not writable")
    yield
    await redis_client.aclose()
    await engine.dispose()
    logger.info("API stopped")


app = FastAPI(
    title=settings.app_name,
    debug=settings.debug,
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(RateLimitMiddleware)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=settings.allowed_trusted_hosts,
)
register_error_handlers(app)
app.include_router(api_router, prefix="/api/v1")


@app.get("/health", tags=["health"])
async def health() -> dict[str, str]:
    return {"status": "healthy"}


@app.get("/ready", tags=["health"])
async def readiness() -> JSONResponse:
    from app.services.system import get_system_status

    state = await get_system_status(engine, redis_client)
    storage_path = Path(settings.quotation_storage_path).resolve()
    storage_ready = storage_path.is_dir() and os.access(storage_path, os.W_OK)
    knowledge_path = Path(settings.knowledge_storage_path).resolve()
    knowledge_storage_ready = knowledge_path.is_dir() and os.access(knowledge_path, os.W_OK)
    vector_ready = True
    if settings.database_url.startswith("postgresql"):
        try:
            async with engine.connect() as connection:
                vector_ready = bool(await connection.scalar(text("SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname='vector')")))
        except Exception:
            vector_ready = False
    ready = (
        state.database == "connected"
        and state.redis == "connected"
        and storage_ready
        and knowledge_storage_ready
        and vector_ready
    )
    return JSONResponse(
        status_code=200 if ready else 503,
        content={
            "status": "ready" if ready else "not_ready",
            "database": state.database,
            "redis": state.redis,
            "storage": "connected" if storage_ready else "disconnected",
            "knowledge_storage": "connected" if knowledge_storage_ready else "disconnected",
            "pgvector": "connected" if vector_ready else "disconnected",
        },
    )
