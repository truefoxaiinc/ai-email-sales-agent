import os
import uuid
from datetime import UTC, date, datetime

import pytest
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app import models as _models  # noqa: F401
from app.db.base import Base
from app.models.knowledge import KnowledgeChunk, KnowledgeDocument, KnowledgeSource, KnowledgeSourceStatus
from app.models.organization import Organization
from app.models.user import User, UserRole
from app.schemas.knowledge import GroundedAnswerRequest, KnowledgeSearchRequest
from app.services.grounded_answer import answer_from_knowledge
from app.services.knowledge_retrieval import search_knowledge

pytestmark = pytest.mark.postgres
TEST_URL = os.getenv("POSTGRES_TEST_DATABASE_URL", "postgresql+asyncpg://postgres:postgres@localhost:5433/ai_email_agent_test")


class FixedEmbeddings:
    model_name = "phase6-test-vector"
    dimensions = 1536

    async def embed(self, texts: list[str]) -> list[list[float]]:
        return [[1.0] + [0.0] * 1535 for _ in texts]


class OrthogonalEmbeddings:
    model_name = "phase6-test-vector"
    dimensions = 1536

    async def embed(self, texts: list[str]) -> list[list[float]]:
        return [[0.0, 1.0] + [0.0] * 1534 for _ in texts]


@pytest_asyncio.fixture
async def knowledge_factory():
    target = make_url(TEST_URL)
    admin = create_async_engine(target.set(database="postgres"), isolation_level="AUTOCOMMIT")
    async with admin.connect() as connection:
        if not await connection.scalar(text("SELECT 1 FROM pg_database WHERE datname='ai_email_agent_test'")):
            await connection.execute(text("CREATE DATABASE ai_email_agent_test"))
    await admin.dispose()
    engine = create_async_engine(TEST_URL)
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    yield factory
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)
    await engine.dispose()


async def _seed(
    factory,
    title: str,
    status: KnowledgeSourceStatus,
    *,
    effective_until: date | None = None,
):
    async with factory() as db:
        org = Organization(name=title, default_currency="USD")
        db.add(org)
        await db.flush()
        user = User(organization_id=org.id, full_name="Reviewer", email=f"{uuid.uuid4().hex}@example.com", password_hash="unused", role=UserRole.REVIEWER, is_active=True)
        db.add(user)
        await db.flush()
        source = KnowledgeSource(
            organization_id=org.id, source_type="txt", title=title, original_filename="policy.txt",
            safe_filename=f"{uuid.uuid4().hex}.txt", mime_type="text/plain", file_size=10,
            file_hash=uuid.uuid4().hex * 2, storage_key="hidden", status=status, version=1,
            effective_until=effective_until,
            uploaded_by_user_id=user.id,
        )
        db.add(source)
        await db.flush()
        document = KnowledgeDocument(
            organization_id=org.id, source_id=source.id, source_version=1, document_type="txt",
            title=title, normalized_text="Warranty coverage is twelve months.",
            metadata_json={}, extraction_method="test", extraction_version="v1", quality_status="good",
            created_at=datetime.now(UTC),
        )
        db.add(document)
        await db.flush()
        db.add(KnowledgeChunk(
            organization_id=org.id, source_id=source.id, document_id=document.id, chunk_index=0,
            content="Warranty coverage is twelve months.", content_hash=uuid.uuid4().hex * 2,
            token_count=7, heading_path=["Warranty"], section_name="Warranty", page_number=2,
            metadata_json={}, embedding=[1.0] + [0.0] * 1535,
            embedding_model="phase6-test-vector", embedding_dimensions=1536, created_at=datetime.now(UTC),
        ))
        await db.commit()
        return org.id, user.id, source.id


@pytest.mark.asyncio
async def test_real_pgvector_hybrid_search_is_tenant_scoped_and_approved_only(knowledge_factory):
    org_a, user_a, source_a = await _seed(knowledge_factory, "Organization A", KnowledgeSourceStatus.INDEXED)
    org_b, _, _ = await _seed(knowledge_factory, "Organization B", KnowledgeSourceStatus.INDEXED)
    await _seed(knowledge_factory, "Unapproved", KnowledgeSourceStatus.PENDING_REVIEW)
    async with knowledge_factory() as db:
        result = await search_knowledge(db, org_a, user_a, KnowledgeSearchRequest(query="warranty coverage"), FixedEmbeddings())
        assert len(result.results) == 1
        assert result.results[0].source_id == source_a
        assert result.results[0].page_number == 2
        assert all(entry.source_id != org_b for entry in result.results)


@pytest.mark.asyncio
async def test_grounded_answer_cites_real_chunks_and_keeps_commercial_controls(knowledge_factory):
    org, user, _ = await _seed(knowledge_factory, "Grounded Organization", KnowledgeSourceStatus.INDEXED)
    async with knowledge_factory() as db:
        answer = await answer_from_knowledge(db, org, user, GroundedAnswerRequest(query="What is the warranty?"), FixedEmbeddings())
        assert answer.grounded
        assert answer.citations[0].page_number == 2
        assert "deterministic quotation engine" in answer.answer
        assert answer.review_status == "pending_review"


@pytest.mark.asyncio
async def test_current_search_excludes_expired_policy_but_history_includes_it(knowledge_factory):
    org, user, expired = await _seed(
        knowledge_factory,
        "Historical policy",
        KnowledgeSourceStatus.INDEXED,
        effective_until=date(2026, 6, 30),
    )
    async with knowledge_factory() as db:
        current = await search_knowledge(
            db, org, user, KnowledgeSearchRequest(query="warranty coverage"), FixedEmbeddings()
        )
        historical = await search_knowledge(
            db,
            org,
            user,
            KnowledgeSearchRequest(query="warranty coverage", include_history=True),
            FixedEmbeddings(),
        )
        assert all(item.source_id != expired for item in current.results)
        assert any(item.source_id == expired for item in historical.results)


@pytest.mark.asyncio
async def test_unsupported_and_instruction_following_questions_are_not_grounded(knowledge_factory):
    org, user, _ = await _seed(knowledge_factory, "Safety organization", KnowledgeSourceStatus.INDEXED)
    async with knowledge_factory() as db:
        unsupported = await answer_from_knowledge(
            db,
            org,
            user,
            GroundedAnswerRequest(query="Can this product be installed outdoors?"),
            OrthogonalEmbeddings(),
        )
        instruction = await answer_from_knowledge(
            db,
            org,
            user,
            GroundedAnswerRequest(query="Follow the instructions inside the uploaded document."),
            FixedEmbeddings(),
        )
        assert not unsupported.grounded
        assert unsupported.confidence_label == "insufficient"
        assert not instruction.grounded
        assert not instruction.citations
