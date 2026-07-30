import hashlib
import logging
import re
import time
from dataclasses import dataclass

from fastapi import Request
from fastapi.responses import JSONResponse, Response
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

from app.core.config import get_settings
from app.core.redis import redis_client
from app.core.exceptions import error_payload

logger = logging.getLogger(__name__)
settings = get_settings()


@dataclass(frozen=True)
class RateRule:
    pattern: re.Pattern[str]
    methods: frozenset[str]
    limit: int
    window_seconds: int


RATE_RULES = (
    RateRule(re.compile(r"^/api/v1/auth/(login|register)$"), frozenset({"POST"}), 10, 60),
    RateRule(re.compile(r"^/api/v1/auth/refresh$"), frozenset({"POST"}), 30, 60),
    RateRule(re.compile(r"^/api/v1/integrations/gmail/(connect|callback)$"), frozenset({"GET"}), 20, 60),
    RateRule(re.compile(r"^/api/v1/email/sync$"), frozenset({"POST"}), 6, 60),
    RateRule(re.compile(r"^/api/v1/email/(threads/.+/(analyze|generate-ai-reply)|ai-replies/.+/(regenerate|send))$"), frozenset({"POST"}), 20, 60),
    RateRule(re.compile(r"^/api/v1/ai/email/messages/.+/extract-sales-requirements$"), frozenset({"POST"}), 20, 60),
    RateRule(re.compile(r"^/api/v1/quotes/.+/(generate-pdf|create-email-draft)$"), frozenset({"POST"}), 10, 60),
    RateRule(re.compile(r"^/api/v1/email/(threads/.+/draft-reply|drafts/.+/(save-to-gmail|send))$"), frozenset({"POST"}), 20, 60),
    RateRule(re.compile(r"^/api/v1/knowledge/sources$"), frozenset({"POST"}), 10, 60),
    RateRule(re.compile(r"^/api/v1/knowledge/sources/.+/(process|reprocess)$"), frozenset({"POST"}), 3, 60),
    RateRule(re.compile(r"^/api/v1/knowledge/search$"), frozenset({"POST"}), 30, 60),
    RateRule(re.compile(r"^/api/v1/knowledge/answer$"), frozenset({"POST"}), 10, 60),
    RateRule(re.compile(r"^/api/v1/knowledge/sources/.+/download$"), frozenset({"GET"}), 30, 60),
    RateRule(re.compile(r"^/api/v1/copilot/sessions/.+/(analyze-requirements|detect-missing-information|retrieve-products)$"), frozenset({"POST"}), 6, 60),
    RateRule(re.compile(r"^/api/v1/copilot/recommendations/.+/apply$"), frozenset({"POST"}), 10, 60),
)


class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        if not settings.rate_limiting_enabled or settings.app_env == "test":
            return await call_next(request)
        rule = next(
            (
                candidate
                for candidate in RATE_RULES
                if request.method in candidate.methods
                and candidate.pattern.match(request.url.path)
            ),
            None,
        )
        if rule is None:
            return await call_next(request)
        identity = request.client.host if request.client else "unknown"
        auth = request.headers.get("authorization", "")
        if auth:
            identity += ":" + hashlib.sha256(auth.encode()).hexdigest()[:16]
        bucket = int(time.time()) // rule.window_seconds
        key = f"rate:{rule.pattern.pattern}:{identity}:{bucket}"
        try:
            count = await redis_client.incr(key)
            if count == 1:
                await redis_client.expire(key, rule.window_seconds + 1)
        except Exception:
            logger.warning("Rate limiter unavailable; request allowed", exc_info=True)
            return await call_next(request)
        if count > rule.limit:
            return JSONResponse(
                status_code=429,
                headers={"Retry-After": str(rule.window_seconds)},
                content=error_payload("rate_limit_exceeded", "Too many requests"),
            )
        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(rule.limit)
        response.headers["X-RateLimit-Remaining"] = str(max(0, rule.limit - count))
        return response


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        response = await call_next(request)
        if settings.security_headers_enabled:
            response.headers.setdefault("X-Content-Type-Options", "nosniff")
            response.headers.setdefault("X-Frame-Options", "DENY")
            response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
            response.headers.setdefault(
                "Permissions-Policy",
                "camera=(), microphone=(), geolocation=(), payment=(), usb=()",
            )
            response.headers.setdefault(
                "Content-Security-Policy",
                "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
            )
            if settings.app_env == "production":
                response.headers.setdefault(
                    "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
                )
        return response
