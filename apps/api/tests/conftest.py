import os

TEST_ENVIRONMENT = {
    "APP_NAME": "AI Email Automation and Quotation Agent",
    "APP_ENV": "test",
    "DEBUG": "false",
    "FRONTEND_URL": "http://localhost:3000",
    "BACKEND_URL": "http://localhost:8000",
    "DATABASE_URL": "postgresql+asyncpg://postgres:postgres@localhost:5432/test",
    "POSTGRES_DB": "test",
    "POSTGRES_USER": "postgres",
    "POSTGRES_PASSWORD": "postgres",
    "REDIS_URL": "redis://localhost:6379/0",
    "JWT_SECRET_KEY": "test-secret-key-that-is-at-least-32-characters",
    "GMAIL_CLIENT_ID": "",
    "GMAIL_CLIENT_SECRET": "",
    "GMAIL_REDIRECT_URI": "http://localhost:8000/callback",
    "OAUTH_TOKEN_ENCRYPTION_KEY": "MDEyMzQ1Njc4OWFiY2RlZjAxMjM0NTY3ODlhYmNkZWY=",
    "AI_API_KEY": "",
    "KNOWLEDGE_ALLOW_SELF_APPROVAL": "false",
}

for key, value in TEST_ENVIRONMENT.items():
    os.environ[key] = value

import asyncio
from collections.abc import AsyncGenerator, Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app import models as _models  # noqa: F401

test_engine = create_async_engine(
    "sqlite+aiosqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestSession = async_sessionmaker(test_engine, expire_on_commit=False)


async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
    async with TestSession() as session:
        yield session


@pytest.fixture()
def client() -> Generator[TestClient, None, None]:
    async def reset_database() -> None:
        async with test_engine.begin() as connection:
            await connection.run_sync(Base.metadata.drop_all)
            await connection.run_sync(Base.metadata.create_all)

    asyncio.run(reset_database())
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def admin_session(client: TestClient) -> dict[str, object]:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Test Organization",
            "full_name": "Test Admin",
            "email": "admin@example.com",
            "password": "SecurePass123!",
            "default_currency": "USD",
        },
    )
    assert response.status_code == 201
    body = response.json()
    return {
        "body": body,
        "headers": {"Authorization": f"Bearer {body['access_token']}"},
    }
