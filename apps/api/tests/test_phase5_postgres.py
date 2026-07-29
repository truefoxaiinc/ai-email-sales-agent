import asyncio
import os
import uuid
from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace

import pytest
import pytest_asyncio
from sqlalchemy import select, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app import models as _models  # noqa: F401
from app.api.v1.quotes import create_quote, revision
from app.db.base import Base
from app.models.ai import EmailAnalysis, EmailCategory, ProcessingStatus, Sentiment, Urgency
from app.models.email import EmailAccount, EmailAccountStatus, EmailMessage, EmailThread, MessageDirection
from app.models.organization import Organization
from app.models.quote import Quote, QuoteCounter, QuoteStatus
from app.models.sales import QuotationReadiness, SalesEnquiryType, SalesRequirement, SalesRequirementStatus
from app.models.user import User, UserRole
from app.schemas.quote import QuoteCreate

pytestmark = pytest.mark.postgres
TEST_URL = os.getenv(
    "POSTGRES_TEST_DATABASE_URL",
    "postgresql+asyncpg://postgres:postgres@localhost:5433/ai_email_agent_test",
)


@pytest_asyncio.fixture
async def postgres_factory():
    target = make_url(TEST_URL)
    if target.database != "ai_email_agent_test":
        raise RuntimeError("PostgreSQL integration tests require the dedicated ai_email_agent_test database")
    admin_url = target.set(database="postgres")
    admin = create_async_engine(admin_url, isolation_level="AUTOCOMMIT")
    async with admin.connect() as connection:
        exists = await connection.scalar(text("SELECT 1 FROM pg_database WHERE datname='ai_email_agent_test'"))
        if not exists:
            await connection.execute(text("CREATE DATABASE ai_email_agent_test"))
    await admin.dispose()

    engine = create_async_engine(TEST_URL, pool_size=10, max_overflow=10)
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    yield factory
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)
    await engine.dispose()


async def seed_organization(factory, name: str, requirement_count: int):
    async with factory() as db:
        org = Organization(name=name, default_currency="USD")
        db.add(org)
        await db.flush()
        user = User(
            organization_id=org.id,
            full_name=f"{name} Admin",
            email=f"{uuid.uuid4().hex}@example.test",
            password_hash="not-used",
            role=UserRole.ADMIN,
            is_active=True,
        )
        db.add(user)
        await db.flush()
        account = EmailAccount(
            organization_id=org.id,
            connected_by_user_id=user.id,
            provider="gmail",
            email_address=f"{name.lower()}@example.test",
            provider_account_id=uuid.uuid4().hex,
            encrypted_access_token="encrypted",
            scopes=["gmail.readonly", "gmail.send"],
            status=EmailAccountStatus.CONNECTED,
        )
        db.add(account)
        await db.flush()
        requirement_ids = []
        for index in range(requirement_count):
            now = datetime.now(UTC)
            thread = EmailThread(
                organization_id=org.id,
                email_account_id=account.id,
                provider_thread_id=f"{name}-thread-{index}",
                subject="Quotation request",
                participant_emails=["buyer@example.test"],
                last_message_at=now,
                snippet="Please quote",
                unread=True,
            )
            db.add(thread)
            await db.flush()
            message = EmailMessage(
                organization_id=org.id,
                email_account_id=account.id,
                thread_id=thread.id,
                provider_message_id=f"{name}-message-{index}",
                provider_thread_id=thread.provider_thread_id,
                sender_email="buyer@example.test",
                recipient_emails=[account.email_address],
                cc_emails=[],
                subject=thread.subject,
                text_body="Please quote two pumps.",
                received_at=now,
                direction=MessageDirection.INCOMING,
                unread=True,
                has_attachments=False,
                raw_headers={},
            )
            db.add(message)
            await db.flush()
            analysis = EmailAnalysis(
                organization_id=org.id,
                email_account_id=account.id,
                thread_id=thread.id,
                email_message_id=message.id,
                category=EmailCategory.QUOTATION_REQUEST,
                confidence=0.99,
                urgency=Urgency.NORMAL,
                sentiment=Sentiment.NEUTRAL,
                language="English",
                requires_reply=True,
                requires_human_review=False,
                summary="Quotation request",
                requested_actions=["prepare quotation"],
                sales_probability=0.99,
                reasoning_summary="Explicit quotation request",
                model_provider="test",
                model_name="test",
                prompt_version=f"postgres-{uuid.uuid4().hex}",
                processing_status=ProcessingStatus.COMPLETED,
                analyzed_at=now,
            )
            db.add(analysis)
            await db.flush()
            requirement = SalesRequirement(
                organization_id=org.id,
                email_thread_id=thread.id,
                email_message_id=message.id,
                ai_analysis_id=analysis.id,
                enquiry_type=SalesEnquiryType.QUOTATION_REQUEST,
                customer_email="buyer@example.test",
                requested_items=[{"raw_description": "pump", "quantity": "2", "unit": "each"}],
                service_requirements=[],
                special_conditions=[],
                missing_fields=[],
                ambiguities=[],
                quotation_readiness=QuotationReadiness.READY_FOR_PRODUCT_MATCHING,
                confidence=0.99,
                extraction_version="postgres-test",
                status=SalesRequirementStatus.REVIEWED,
                reviewed_by_user_id=user.id,
                reviewed_at=now,
            )
            db.add(requirement)
            await db.flush()
            requirement_ids.append(requirement.id)
        await db.commit()
        return SimpleNamespace(id=user.id, organization_id=org.id, role=UserRole.ADMIN), requirement_ids


def payload():
    today = date.today()
    return QuoteCreate(currency="USD", issue_date=today, valid_until=today + timedelta(days=30))


@pytest.mark.asyncio
async def test_concurrent_quote_numbers_are_unique_per_organization(postgres_factory):
    user_a, requirements_a = await seed_organization(postgres_factory, "OrgA", 3)
    user_b, requirements_b = await seed_organization(postgres_factory, "OrgB", 1)

    async def create(requirement_id, user):
        async with postgres_factory() as db:
            quote = await create_quote(requirement_id, payload(), user, db)
            return quote.quote_number

    numbers_a, number_b = await asyncio.gather(
        asyncio.gather(*(create(requirement_id, user_a) for requirement_id in requirements_a)),
        create(requirements_b[0], user_b),
    )
    assert sorted(numbers_a) == [
        f"Q-{date.today().year}-000001",
        f"Q-{date.today().year}-000002",
        f"Q-{date.today().year}-000003",
    ]
    assert number_b == f"Q-{date.today().year}-000001"
    assert len(set(numbers_a)) == 3

    async with postgres_factory() as db:
        quotes_a = list((await db.scalars(select(Quote).where(Quote.organization_id == user_a.organization_id))).all())
        assert len(quotes_a) == 3
        counter = await db.get(QuoteCounter, {"organization_id": user_a.organization_id, "year": date.today().year})
        assert counter.next_value == 4


@pytest.mark.asyncio
async def test_revision_preserves_number_and_increments_version(postgres_factory):
    user, requirements = await seed_organization(postgres_factory, "RevisionOrg", 1)
    async with postgres_factory() as db:
        quote = await create_quote(requirements[0], payload(), user, db)
        quote_id, quote_number = quote.id, quote.quote_number
    async with postgres_factory() as db:
        stored = await db.get(Quote, quote_id)
        stored.status = QuoteStatus.APPROVED
        await db.commit()
    async with postgres_factory() as db:
        revised = await revision(quote_id, user, db)
        assert revised.quote_number == quote_number
        assert revised.version_number == 2
        assert revised.status == QuoteStatus.DRAFT
