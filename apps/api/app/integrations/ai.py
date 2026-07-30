import asyncio
import json
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Generic, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from app.core.config import get_settings
from app.schemas.ai import EmailClassification, ReplyContent
from app.schemas.sales import SalesRequirementExtraction
from app.schemas.copilot_requirement_analysis import RequirementAnalysis

logger = logging.getLogger(__name__)
settings = get_settings()
T = TypeVar("T", bound=BaseModel)


class AIProviderError(RuntimeError):
    pass


class AIProviderUnavailable(AIProviderError):
    pass


class AIResponseError(AIProviderError):
    pass


@dataclass
class AIResult(Generic[T]):
    data: T
    input_tokens: int | None = None
    output_tokens: int | None = None


class AIProvider(ABC):
    provider_name: str
    model_name: str

    @abstractmethod
    async def classify_email(self, system_prompt: str, content: str) -> AIResult[EmailClassification]: ...

    @abstractmethod
    async def extract_email_information(self, system_prompt: str, content: str) -> AIResult[SalesRequirementExtraction]: ...

    @abstractmethod
    async def generate_reply(self, system_prompt: str, content: str) -> AIResult[ReplyContent]: ...

    @abstractmethod
    async def revise_reply(self, system_prompt: str, content: str) -> AIResult[ReplyContent]: ...

    @abstractmethod
    async def summarize_thread(self, system_prompt: str, content: str) -> AIResult[dict]: ...

    async def close(self) -> None:
        return None

    async def analyze_copilot_requirements(self, system_prompt: str, content: str) -> AIResult[RequirementAnalysis]:
        raise AIProviderUnavailable("AI provider does not support Copilot requirement analysis")


class OpenAIProvider(AIProvider):
    provider_name = "openai"

    def __init__(self, client: httpx.AsyncClient | None = None) -> None:
        self.model_name = settings.ai_model
        self._owns_client = client is None
        self.client = client or httpx.AsyncClient(timeout=settings.ai_timeout_seconds)

    async def close(self) -> None:
        if self._owns_client:
            await self.client.aclose()

    async def _completion(self, system_prompt: str, content: str) -> tuple[dict[str, Any], int | None, int | None]:
        api_key = settings.ai_api_key.get_secret_value()
        if not api_key:
            raise AIProviderUnavailable("AI provider is not configured")
        payload = {
            "model": self.model_name,
            "temperature": settings.ai_temperature,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": content},
            ],
        }
        last_error: Exception | None = None
        for attempt in range(settings.ai_max_retries + 1):
            try:
                response = await self.client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                    json=payload,
                )
                if response.status_code in {408, 409, 429, 500, 502, 503, 504} and attempt < settings.ai_max_retries:
                    await asyncio.sleep(min(2**attempt, 4))
                    continue
                if response.is_error:
                    logger.warning("AI provider request failed", extra={"status": response.status_code, "provider": self.provider_name})
                    raise AIProviderUnavailable("AI provider request failed")
                body = response.json()
                raw = body["choices"][0]["message"]["content"]
                parsed = json.loads(raw)
                usage = body.get("usage", {})
                return parsed, usage.get("prompt_tokens"), usage.get("completion_tokens")
            except (httpx.TimeoutException, httpx.NetworkError) as error:
                last_error = error
                if attempt < settings.ai_max_retries:
                    await asyncio.sleep(min(2**attempt, 4))
                    continue
                raise AIProviderUnavailable("AI provider is temporarily unavailable") from error
            except (json.JSONDecodeError, KeyError, IndexError, TypeError) as error:
                raise AIResponseError("AI provider returned an invalid response") from error
        raise AIProviderUnavailable("AI provider is temporarily unavailable") from last_error

    async def _validated(self, schema: type[T], system_prompt: str, content: str) -> AIResult[T]:
        raw, input_tokens, output_tokens = await self._completion(system_prompt, content)
        try:
            return AIResult(schema.model_validate(raw), input_tokens, output_tokens)
        except ValidationError:
            correction = (
                f"{content}\n\nCORRECTION: Your previous JSON failed schema validation. "
                f"Return only valid JSON matching this schema:\n{json.dumps(schema.model_json_schema())}"
            )
            raw, retry_input, retry_output = await self._completion(system_prompt, correction)
            try:
                return AIResult(
                    schema.model_validate(raw),
                    (input_tokens or 0) + (retry_input or 0) or None,
                    (output_tokens or 0) + (retry_output or 0) or None,
                )
            except ValidationError as error:
                raise AIResponseError("AI response did not match the required schema") from error

    async def classify_email(self, system_prompt: str, content: str) -> AIResult[EmailClassification]:
        return await self._validated(EmailClassification, system_prompt, content)

    async def extract_email_information(self, system_prompt: str, content: str) -> AIResult[SalesRequirementExtraction]:
        return await self._validated(SalesRequirementExtraction, system_prompt, content)

    async def generate_reply(self, system_prompt: str, content: str) -> AIResult[ReplyContent]:
        return await self._validated(ReplyContent, system_prompt, content)

    async def revise_reply(self, system_prompt: str, content: str) -> AIResult[ReplyContent]:
        return await self._validated(ReplyContent, system_prompt, content)

    async def summarize_thread(self, system_prompt: str, content: str) -> AIResult[dict]:
        data, input_tokens, output_tokens = await self._completion(system_prompt, content)
        return AIResult(data, input_tokens, output_tokens)

    async def analyze_copilot_requirements(self, system_prompt: str, content: str) -> AIResult[RequirementAnalysis]:
        return await self._validated(RequirementAnalysis, system_prompt, content)


def create_ai_provider() -> AIProvider:
    if settings.ai_provider == "openai":
        return OpenAIProvider()
    raise AIProviderUnavailable("Configured AI provider is unsupported")
