import asyncio
from abc import ABC, abstractmethod

import httpx

from app.core.config import get_settings

settings = get_settings()


class EmbeddingProviderError(RuntimeError):
    pass


class EmbeddingsProvider(ABC):
    model_name: str
    dimensions: int

    @abstractmethod
    async def embed(self, texts: list[str]) -> list[list[float]]: ...

    async def close(self) -> None:
        return None


class OpenAIEmbeddingsProvider(EmbeddingsProvider):
    def __init__(self, client: httpx.AsyncClient | None = None) -> None:
        self.model_name = settings.knowledge_embedding_model
        self.dimensions = settings.knowledge_embedding_dimensions
        self._owns_client = client is None
        self.client = client or httpx.AsyncClient(timeout=settings.ai_timeout_seconds)

    async def close(self) -> None:
        if self._owns_client:
            await self.client.aclose()

    async def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts or len(texts) > settings.knowledge_embedding_batch_size:
            raise EmbeddingProviderError("Invalid embedding batch size")
        key = settings.ai_api_key.get_secret_value()
        if not key:
            raise EmbeddingProviderError("Embedding provider is not configured")
        for attempt in range(settings.knowledge_processing_max_retries + 1):
            try:
                response = await self.client.post(
                    "https://api.openai.com/v1/embeddings",
                    headers={"Authorization": f"Bearer {key}"},
                    json={"model": self.model_name, "input": texts, "dimensions": self.dimensions},
                )
                if response.status_code in {408, 409, 429, 500, 502, 503, 504} and attempt < settings.knowledge_processing_max_retries:
                    await asyncio.sleep(min(2**attempt, 8))
                    continue
                if response.is_error:
                    raise EmbeddingProviderError("Embedding provider request failed")
                vectors = [entry["embedding"] for entry in sorted(response.json()["data"], key=lambda item: item["index"])]
                if len(vectors) != len(texts) or any(len(vector) != self.dimensions for vector in vectors):
                    raise EmbeddingProviderError("Embedding provider returned invalid dimensions")
                return vectors
            except (httpx.TimeoutException, httpx.NetworkError) as error:
                if attempt >= settings.knowledge_processing_max_retries:
                    raise EmbeddingProviderError("Embedding provider is temporarily unavailable") from error
                await asyncio.sleep(min(2**attempt, 8))
        raise EmbeddingProviderError("Embedding provider failed")


def create_embeddings_provider() -> EmbeddingsProvider:
    return OpenAIEmbeddingsProvider()
