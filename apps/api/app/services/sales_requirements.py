import html
import json
import uuid
from datetime import UTC, datetime
from decimal import Decimal

import bleach
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.integrations.ai import AIProvider
from app.models.ai import AIReplyDraft, ApprovalStatus, EmailAnalysis, GenerationStatus, ProcessingStatus, ReplyTone
from app.models.email import EmailMessage, EmailThread, MessageDirection
from app.models.organization import Organization
from app.models.sales import QuotationReadiness, SalesRequirement, SalesRequirementStatus
from app.schemas.sales import SalesRequirementExtraction
from app.services.ai_analysis import add_usage, message_text
from app.services.ai_safety import clean_email_content, redact_sensitive_data
from app.services.audit import add_audit_log
from app.services.prompt_service import sales_extraction_prompt

settings = get_settings()
SALES_CATEGORIES = {
    "sales_enquiry", "quotation_request", "product_enquiry", "service_enquiry",
    "pricing_enquiry", "bulk_order_enquiry", "renewal_enquiry",
}
LEGAL_TERMS = {"indemnity", "liquidated damages", "unlimited liability", "exclusive jurisdiction"}


def is_sales_analysis(analysis: EmailAnalysis) -> bool:
    return (
        analysis.processing_status == ProcessingStatus.COMPLETED
        and analysis.category is not None
        and analysis.category.value in SALES_CATEGORIES
    )


def _item_dict(item) -> dict:
    return item.model_dump(mode="json") if hasattr(item, "model_dump") else item


def calculated_missing_fields(data: SalesRequirementExtraction | SalesRequirement) -> list[str]:
    items = data.requested_items or []
    services = data.service_requirements or []
    missing = set(data.missing_fields or [])
    if not items and not services:
        missing.add("requested_items_or_service")
    for index, raw_item in enumerate(items):
        item = _item_dict(raw_item)
        if not str(item.get("raw_description", "")).strip():
            missing.add(f"requested_items.{index}.raw_description")
        if item.get("quantity") is None:
            missing.add(f"requested_items.{index}.quantity")
    if items and not data.delivery_location:
        missing.add("delivery_location")
    return sorted(missing)


def determine_readiness(data: SalesRequirementExtraction | SalesRequirement) -> QuotationReadiness:
    items = data.requested_items or []
    services = data.service_requirements or []
    if not items and not services:
        return QuotationReadiness.INSUFFICIENT_INFORMATION
    ambiguities = data.ambiguities or []
    special = data.special_conditions or []
    quantities = [
        Decimal(str(_item_dict(item)["quantity"])) for item in [*items, *services]
        if _item_dict(item).get("quantity") is not None
    ]
    risky_text = " ".join([*ambiguities, *special]).lower()
    if ambiguities or any(term in risky_text for term in LEGAL_TERMS) or any(quantity >= 10_000 for quantity in quantities):
        return QuotationReadiness.MANUAL_REVIEW_REQUIRED
    if calculated_missing_fields(data):
        return QuotationReadiness.NEEDS_CLARIFICATION
    return QuotationReadiness.READY_FOR_PRODUCT_MATCHING


def _thread_context(messages: list[EmailMessage], latest: EmailMessage) -> str:
    latest_text = clean_email_content(message_text(latest), 10_000)
    earlier = "\n\n".join(
        f"{message.direction.value.upper()} | From: {message.sender_email or 'unknown'} | Subject: {message.subject}\n"
        f"{clean_email_content(message_text(message), 3000)}"
        for message in messages if message.id != latest.id
    )
    available = max(0, settings.sales_extraction_max_context_chars - len(latest_text) - 500)
    # Keep the end of earlier context and the complete latest request.
    return f"EARLIER THREAD CONTEXT:\n{earlier[-available:]}\n\nLATEST CUSTOMER MESSAGE:\n{latest_text}"


async def extract_sales_requirements(
    db: AsyncSession,
    message: EmailMessage,
    analysis: EmailAnalysis,
    user_id: uuid.UUID,
    provider: AIProvider,
    force: bool = False,
) -> SalesRequirement:
    if message.direction != MessageDirection.INCOMING:
        raise ValueError("Only incoming messages can have sales requirements extracted")
    if analysis.organization_id != message.organization_id or analysis.email_message_id != message.id:
        raise ValueError("The email analysis does not belong to this message")
    if not is_sales_analysis(analysis):
        raise ValueError("The email is not classified as a sales-related enquiry")
    version, prompt = sales_extraction_prompt()
    existing = await db.scalar(
        select(SalesRequirement).where(
            SalesRequirement.organization_id == message.organization_id,
            SalesRequirement.email_message_id == message.id,
            SalesRequirement.extraction_version == version,
            SalesRequirement.status != SalesRequirementStatus.REJECTED,
        ).order_by(SalesRequirement.created_at.desc())
    )
    if existing and not force:
        return existing

    messages = list((await db.scalars(
        select(EmailMessage).where(
            EmailMessage.organization_id == message.organization_id,
            EmailMessage.thread_id == message.thread_id,
        ).order_by(func.coalesce(EmailMessage.received_at, EmailMessage.sent_at).asc()).limit(20)
    )).all())
    content = _thread_context(messages, message)
    if settings.ai_redact_sensitive_data:
        content = redact_sensitive_data(content)
    result = await provider.extract_email_information(prompt, content)
    extracted = SalesRequirementExtraction.model_validate(result.data)
    if not extracted.is_sales_related:
        raise ValueError("The extraction result did not identify a sales enquiry")

    requirement = SalesRequirement(
        organization_id=message.organization_id,
        email_thread_id=message.thread_id,
        email_message_id=message.id,
        ai_analysis_id=analysis.id,
        enquiry_type=extracted.enquiry_type,
        customer_name=extracted.customer_name,
        company_name=extracted.company_name,
        customer_email=(
            str(extracted.customer_email).strip().lower()
            if extracted.customer_email
            else (message.sender_email.strip().lower() if message.sender_email else None)
        ),
        customer_phone=extracted.customer_phone,
        requested_items=extracted.model_dump(mode="json")["requested_items"],
        service_requirements=extracted.model_dump(mode="json")["service_requirements"],
        delivery_location=extracted.delivery_location,
        delivery_postcode=extracted.delivery_postcode,
        requested_delivery_date=extracted.requested_delivery_date,
        budget_amount=extracted.budget,
        budget_currency=extracted.currency,
        payment_terms_requested=extracted.payment_terms_requested,
        installation_required=extracted.installation_required,
        warranty_requested=extracted.warranty_requested,
        special_conditions=extracted.special_conditions,
        missing_fields=[],
        ambiguities=extracted.ambiguities,
        quotation_readiness=QuotationReadiness.NEEDS_CLARIFICATION,
        confidence=extracted.confidence,
        extraction_version=version,
        status=SalesRequirementStatus.EXTRACTED,
    )
    requirement.missing_fields = calculated_missing_fields(extracted)
    requirement.quotation_readiness = determine_readiness(requirement)
    db.add(requirement)
    await db.flush()
    add_usage(db, message.organization_id, user_id, "extract_sales_requirements", provider, result.input_tokens, result.output_tokens, True)
    add_audit_log(db, message.organization_id, user_id, "sales_requirements_extracted", "sales_requirement", requirement.id, {
        "message_id": str(message.id), "readiness": requirement.quotation_readiness.value,
    })
    await db.commit()
    await db.refresh(requirement)
    return requirement


def validate_review(requirement: SalesRequirement) -> None:
    if not requirement.requested_items and not requirement.service_requirements:
        raise ValueError("At least one requested item or service is required")
    for item in [*requirement.requested_items, *requirement.service_requirements]:
        if item.get("quantity") is not None and Decimal(str(item["quantity"])) <= 0:
            raise ValueError("Quantities must be positive")
    if requirement.budget_amount is not None and not requirement.budget_currency:
        raise ValueError("Currency is required when budget is provided")


async def generate_clarification_draft(
    db: AsyncSession, requirement: SalesRequirement, user_id: uuid.UUID
) -> AIReplyDraft:
    if requirement.status == SalesRequirementStatus.REJECTED:
        raise ValueError("Rejected requirements cannot create clarification drafts")
    if requirement.quotation_readiness == QuotationReadiness.READY_FOR_PRODUCT_MATCHING:
        raise ValueError("This requirement does not need clarification")
    if requirement.clarification_draft_id:
        existing = await db.get(AIReplyDraft, requirement.clarification_draft_id)
        if existing and existing.organization_id == requirement.organization_id:
            return existing
    message = await db.scalar(select(EmailMessage).where(
        EmailMessage.id == requirement.email_message_id,
        EmailMessage.organization_id == requirement.organization_id,
    ))
    thread = await db.scalar(select(EmailThread).where(
        EmailThread.id == requirement.email_thread_id,
        EmailThread.organization_id == requirement.organization_id,
    ))
    organization = await db.get(Organization, requirement.organization_id)
    if not message or not thread or not message.sender_email:
        raise ValueError("The original email reply context is unavailable")
    descriptions = [
        f"{item.get('quantity') or ''} {item.get('unit') or ''} {item.get('raw_description') or ''}".strip()
        for item in [*requirement.requested_items, *requirement.service_requirements]
    ]
    understood = ", ".join(descriptions) or "your enquiry"
    questions = [*requirement.missing_fields, *requirement.ambiguities]
    readable = [value.replace("_", " ").replace(".", " ") for value in questions]
    numbered = "\n".join(f"{index}. Please confirm {value}" for index, value in enumerate(readable, 1))
    greeting = f"Dear {requirement.customer_name}," if requirement.customer_name else "Hello,"
    signature = organization.name if organization else "Sales Team"
    text_body = (
        f"{greeting}\n\nThank you for your enquiry regarding {understood}.\n\n"
        f"To proceed accurately, could you please confirm:\n\n{numbered or '1. Any remaining requirement details or ambiguities'}\n\n"
        f"Once we receive these details, we will proceed with the next step.\n\nBest regards,\n{signature}"
    )
    safe_html = "<p>" + "</p><p>".join(
        html.escape(part).replace("\n", "<br>") for part in text_body.split("\n\n")
    ) + "</p>"
    draft = AIReplyDraft(
        organization_id=requirement.organization_id,
        email_account_id=message.email_account_id,
        thread_id=thread.id,
        reply_to_message_id=message.id,
        email_analysis_id=requirement.ai_analysis_id,
        recipient_emails=[message.sender_email],
        cc_emails=[],
        subject=thread.subject if thread.subject.lower().startswith("re:") else f"Re: {thread.subject}",
        text_body=text_body,
        html_body=bleach.clean(safe_html, tags=["p", "br"], attributes={}, strip=True),
        tone=ReplyTone.PROFESSIONAL,
        language="English",
        model_provider="deterministic",
        model_name="clarification-template",
        prompt_version="clarification-v1",
        generation_status=GenerationStatus.COMPLETED,
        approval_status=ApprovalStatus.PENDING_REVIEW,
        generated_by_ai=False,
    )
    db.add(draft)
    await db.flush()
    requirement.clarification_draft_id = draft.id
    add_audit_log(db, requirement.organization_id, user_id, "clarification_draft_generated", "sales_requirement", requirement.id, {
        "draft_id": str(draft.id), "thread_id": str(thread.id),
    })
    await db.commit()
    await db.refresh(draft)
    return draft
