import logging
import uuid
from datetime import UTC, datetime

import bleach
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.integrations.ai import AIProvider, AIProviderError
from app.models.ai import AIUsageRecord, EmailAnalysis, ProcessingStatus
from app.models.customer import Customer, CustomerContact
from app.models.email import EmailMessage, MessageDirection
from app.schemas.ai import EmailClassification
from app.services.ai_safety import clean_email_content, detect_prompt_injection, redact_sensitive_data
from app.services.audit import add_audit_log
from app.services.prompt_service import classification_prompt

logger = logging.getLogger(__name__)
settings = get_settings()
PUBLIC_DOMAINS = {"gmail.com", "outlook.com", "hotmail.com", "yahoo.com", "icloud.com", "proton.me"}


def message_text(message: EmailMessage) -> str:
    if message.text_body:
        return message.text_body
    return bleach.clean(message.html_body or "", tags=[], strip=True)


async def match_customer(db: AsyncSession, organization_id: uuid.UUID, sender_email: str | None) -> Customer | None:
    if not sender_email:
        return None
    email = sender_email.strip().lower()
    contact_customer_id = await db.scalar(
        select(CustomerContact.customer_id).where(
            CustomerContact.organization_id == organization_id,
            func.lower(CustomerContact.email) == email,
        )
    )
    if contact_customer_id:
        return await db.scalar(select(Customer).where(Customer.id == contact_customer_id, Customer.organization_id == organization_id))
    customer = await db.scalar(
        select(Customer).where(Customer.organization_id == organization_id, func.lower(Customer.email) == email)
    )
    if customer:
        return customer
    domain = email.rsplit("@", 1)[-1]
    if domain in PUBLIC_DOMAINS or "." not in domain:
        return None
    matches = (
        await db.scalars(
            select(Customer).where(
                Customer.organization_id == organization_id,
                func.lower(Customer.email).like(f"%@{domain}"),
            ).limit(2)
        )
    ).all()
    return matches[0] if len(matches) == 1 else None


def add_usage(
    db: AsyncSession,
    organization_id: uuid.UUID,
    user_id: uuid.UUID | None,
    operation: str,
    provider: AIProvider,
    input_tokens: int | None,
    output_tokens: int | None,
    success: bool,
    error_type: str | None = None,
) -> None:
    db.add(AIUsageRecord(
        organization_id=organization_id, user_id=user_id, operation=operation,
        provider=provider.provider_name, model=provider.model_name,
        input_tokens=input_tokens, output_tokens=output_tokens,
        estimated_cost=None, success=success, error_type=error_type,
    ))


async def analyze_message(
    db: AsyncSession,
    message: EmailMessage,
    user_id: uuid.UUID | None,
    provider: AIProvider,
    force: bool = False,
) -> EmailAnalysis:
    if message.direction != MessageDirection.INCOMING:
        raise ValueError("Only incoming messages can be analyzed")
    prompt_version, system_prompt = classification_prompt()
    existing = await db.scalar(
        select(EmailAnalysis).where(
            EmailAnalysis.organization_id == message.organization_id,
            EmailAnalysis.email_message_id == message.id,
            EmailAnalysis.prompt_version == prompt_version,
            EmailAnalysis.processing_status == ProcessingStatus.COMPLETED,
        ).order_by(EmailAnalysis.analyzed_at.desc())
    )
    if existing and not force:
        return existing
    if existing:
        existing.processing_status = ProcessingStatus.SKIPPED

    analysis = EmailAnalysis(
        organization_id=message.organization_id,
        email_account_id=message.email_account_id,
        thread_id=message.thread_id,
        email_message_id=message.id,
        model_provider=provider.provider_name,
        model_name=provider.model_name,
        prompt_version=prompt_version,
        processing_status=ProcessingStatus.PROCESSING,
        requested_actions=[],
    )
    db.add(analysis)
    await db.flush()
    add_audit_log(db, message.organization_id, user_id, "email_analysis_started", "email_analysis", analysis.id, {"message_id": str(message.id)})

    thread_messages = (
        await db.scalars(
            select(EmailMessage).where(
                EmailMessage.organization_id == message.organization_id,
                EmailMessage.thread_id == message.thread_id,
            ).order_by(func.coalesce(EmailMessage.received_at, EmailMessage.sent_at).desc()).limit(6)
        )
    ).all()
    cleaned = clean_email_content(message_text(message))
    warning = detect_prompt_injection(cleaned)
    context = "\n\n".join(
        f"{item.direction.value.upper()} | {item.subject}\n{clean_email_content(message_text(item), 2500)}"
        for item in reversed(thread_messages)
    )
    prompt_content = f"LATEST MESSAGE:\n{cleaned}\n\nTHREAD CONTEXT:\n{context}"[:24_000]
    if settings.ai_redact_sensitive_data:
        prompt_content = redact_sensitive_data(prompt_content)
    try:
        result = await provider.classify_email(system_prompt, prompt_content)
        classification: EmailClassification = result.data
        customer = await match_customer(db, message.organization_id, message.sender_email)
        values = classification.model_dump()
        for key, value in values.items():
            setattr(analysis, key, value)
        if warning:
            analysis.requires_human_review = True
            analysis.security_warning = warning
        analysis.detected_customer_id = customer.id if customer else None
        if customer:
            analysis.detected_customer_name = customer.company_name
            analysis.detected_customer_email = message.sender_email
        analysis.processing_status = ProcessingStatus.COMPLETED
        analysis.analyzed_at = datetime.now(UTC)
        add_usage(db, message.organization_id, user_id, "classify_email", provider, result.input_tokens, result.output_tokens, True)
        add_audit_log(db, message.organization_id, user_id, "email_analysis_completed", "email_analysis", analysis.id, {"category": analysis.category.value, "requires_human_review": analysis.requires_human_review})
    except AIProviderError as error:
        analysis.processing_status = ProcessingStatus.FAILED
        analysis.error_message = str(error)[:500]
        analysis.analyzed_at = datetime.now(UTC)
        add_usage(db, message.organization_id, user_id, "classify_email", provider, None, None, False, type(error).__name__)
        add_audit_log(db, message.organization_id, user_id, "email_analysis_failed", "email_analysis", analysis.id, {"error_type": type(error).__name__})
        logger.warning("Email analysis failed", extra={"message_id": str(message.id), "error_type": type(error).__name__})
    await db.commit()
    await db.refresh(analysis)
    return analysis
