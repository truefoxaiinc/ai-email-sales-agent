import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)


def error_payload(code: str, message: str, details: Any = None) -> dict[str, Any]:
    return {"error": {"code": code, "message": message, "details": details}}


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(StarletteHTTPException)
    async def http_error_handler(
        request: Request, exception: StarletteHTTPException
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exception.status_code,
            content=error_payload(
                f"http_{exception.status_code}", str(exception.detail)
            ),
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        request: Request, exception: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content=error_payload(
                "validation_error",
                "Request validation failed",
                jsonable_encoder(exception.errors()),
            ),
        )

    @app.exception_handler(Exception)
    async def unexpected_error_handler(
        request: Request, exception: Exception
    ) -> JSONResponse:
        logger.exception(
            "Unhandled application error",
            extra={"method": request.method, "path": request.url.path},
        )
        return JSONResponse(
            status_code=500,
            content=error_payload(
                "internal_server_error", "An unexpected error occurred"
            ),
        )
