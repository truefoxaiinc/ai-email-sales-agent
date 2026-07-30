from functools import lru_cache
from typing import Literal
from decimal import Decimal
import base64
from urllib.parse import urlparse

from pydantic import AnyHttpUrl, Field, RedisDsn, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = Field(min_length=1)
    app_env: Literal["development", "test", "staging", "production"]
    debug: bool
    frontend_url: AnyHttpUrl
    backend_url: AnyHttpUrl
    cors_allowed_origins: str = ""
    database_url: str = Field(min_length=1)
    postgres_db: str = Field(min_length=1)
    postgres_user: str = Field(min_length=1)
    postgres_password: SecretStr
    redis_url: RedisDsn
    jwt_secret_key: SecretStr = Field(min_length=32)
    access_token_expire_minutes: int = Field(default=30, ge=1)
    refresh_token_expire_days: int = Field(default=7, ge=1)
    gmail_client_id: str = ""
    gmail_client_secret: SecretStr = SecretStr("")
    gmail_redirect_uri: AnyHttpUrl
    oauth_token_encryption_key: SecretStr = Field(min_length=44, max_length=44)
    ai_api_key: SecretStr = SecretStr("")
    ai_provider: Literal["openai"] = "openai"
    ai_model: str = Field(default="gpt-4.1-mini", min_length=1, max_length=100)
    ai_timeout_seconds: float = Field(default=30, ge=1, le=120)
    ai_max_retries: int = Field(default=2, ge=0, le=5)
    ai_temperature: float = Field(default=0.2, ge=0, le=2)
    auto_analyze_incoming_emails: bool = False
    auto_generate_reply_drafts: bool = False
    ai_redact_sensitive_data: bool = True
    sales_extraction_max_context_chars: int = Field(default=24_000, ge=2_000, le=100_000)
    allow_self_approval: bool = False
    max_manual_discount_percentage: Decimal = Field(default=Decimal("20"), ge=0, le=100)
    quotation_storage_path: str = "storage/quotations"
    trusted_hosts: str = "localhost,127.0.0.1,testserver"
    rate_limiting_enabled: bool = True
    security_headers_enabled: bool = True
    knowledge_storage_path: str = "storage/knowledge"
    knowledge_max_file_size: int = Field(default=25_000_000, ge=1_024, le=100_000_000)
    knowledge_max_extracted_size: int = Field(default=10_000_000, ge=1_024, le=50_000_000)
    knowledge_max_csv_rows: int = Field(default=50_000, ge=1, le=1_000_000)
    knowledge_max_csv_columns: int = Field(default=200, ge=1, le=2_000)
    knowledge_chunk_target_tokens: int = Field(default=600, ge=100, le=4_000)
    knowledge_chunk_max_tokens: int = Field(default=800, ge=100, le=8_000)
    knowledge_chunk_overlap_tokens: int = Field(default=80, ge=0, le=1_000)
    knowledge_embedding_model: str = Field(default="text-embedding-3-small", min_length=1, max_length=100)
    knowledge_embedding_dimensions: int = Field(default=1536, ge=128, le=4096)
    knowledge_embedding_batch_size: int = Field(default=32, ge=1, le=256)
    knowledge_search_top_k: int = Field(default=8, ge=1, le=50)
    knowledge_search_vector_candidates: int = Field(default=40, ge=1, le=200)
    knowledge_search_lexical_candidates: int = Field(default=40, ge=1, le=200)
    knowledge_answer_min_combined_score: float = Field(default=0.35, ge=0, le=1)
    knowledge_processing_max_retries: int = Field(default=3, ge=0, le=10)
    knowledge_allow_self_approval: bool = False
    copilot_product_weight_technical: int = Field(default=35, ge=0, le=100)
    copilot_product_weight_coverage: int = Field(default=30, ge=0, le=100)
    copilot_product_weight_compliance: int = Field(default=15, ge=0, le=100)
    copilot_product_weight_completeness: int = Field(default=10, ge=0, le=100)
    copilot_product_weight_confidence: int = Field(default=5, ge=0, le=100)
    copilot_product_weight_availability: int = Field(default=5, ge=0, le=100)
    copilot_product_missing_penalty: int = Field(default=20, ge=0, le=100)

    model_config = SettingsConfigDict(
        env_file=(".env", "../../.env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, value: str) -> str:
        if not value.startswith(("postgresql+asyncpg://", "sqlite+aiosqlite://")):
            raise ValueError(
                "DATABASE_URL must use postgresql+asyncpg:// "
                "(sqlite+aiosqlite:// is allowed for tests)"
            )
        return value

    @field_validator("postgres_password")
    @classmethod
    def validate_postgres_password(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value():
            raise ValueError("POSTGRES_PASSWORD must not be empty")
        return value

    @field_validator("oauth_token_encryption_key")
    @classmethod
    def validate_oauth_encryption_key(cls, value: SecretStr) -> SecretStr:
        try:
            decoded = base64.urlsafe_b64decode(value.get_secret_value().encode())
        except (ValueError, TypeError):
            raise ValueError(
                "OAUTH_TOKEN_ENCRYPTION_KEY must be a valid Fernet key"
            ) from None
        if len(decoded) != 32:
            raise ValueError(
                "OAUTH_TOKEN_ENCRYPTION_KEY must encode exactly 32 bytes"
            )
        return value

    @model_validator(mode="after")
    def validate_environment_consistency(self) -> "Settings":
        if self.app_env == "production" and self.debug:
            raise ValueError("DEBUG must be false in production")
        if self.auto_generate_reply_drafts and not self.auto_analyze_incoming_emails:
            raise ValueError(
                "AUTO_GENERATE_REPLY_DRAFTS requires AUTO_ANALYZE_INCOMING_EMAILS"
            )
        if self.knowledge_chunk_target_tokens > self.knowledge_chunk_max_tokens:
            raise ValueError("KNOWLEDGE_CHUNK_TARGET_TOKENS cannot exceed KNOWLEDGE_CHUNK_MAX_TOKENS")
        if self.knowledge_chunk_overlap_tokens >= self.knowledge_chunk_target_tokens:
            raise ValueError("KNOWLEDGE_CHUNK_OVERLAP_TOKENS must be smaller than the target")
        product_weights = (
            self.copilot_product_weight_technical
            + self.copilot_product_weight_coverage
            + self.copilot_product_weight_compliance
            + self.copilot_product_weight_completeness
            + self.copilot_product_weight_confidence
            + self.copilot_product_weight_availability
        )
        if product_weights != 100:
            raise ValueError("Copilot product scoring weights must total 100")
        if self.app_env == "production":
            if self.jwt_secret_key.get_secret_value().startswith("replace-with-"):
                raise ValueError("JWT_SECRET_KEY must be replaced in production")
            if self.postgres_password.get_secret_value() == "postgres":
                raise ValueError("POSTGRES_PASSWORD must be replaced in production")
            if (
                self.oauth_token_encryption_key.get_secret_value()
                == "MDEyMzQ1Njc4OWFiY2RlZjAxMjM0NTY3ODlhYmNkZWY="
            ):
                raise ValueError(
                    "OAUTH_TOKEN_ENCRYPTION_KEY must be replaced in production"
                )
            if "*" in self.allowed_trusted_hosts:
                raise ValueError("TRUSTED_HOSTS must not contain '*' in production")
        return self

    @property
    def allowed_cors_origins(self) -> list[str]:
        origins = {str(self.frontend_url).rstrip("/")}
        origins.update(
            origin.strip().rstrip("/")
            for origin in self.cors_allowed_origins.split(",")
            if origin.strip()
        )
        return sorted(origins)

    @property
    def allowed_trusted_hosts(self) -> list[str]:
        hosts = {
            host.strip()
            for host in self.trusted_hosts.split(",")
            if host.strip()
        }
        for url in (str(self.frontend_url), str(self.backend_url)):
            if hostname := urlparse(url).hostname:
                hosts.add(hostname)
        return sorted(hosts)


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
