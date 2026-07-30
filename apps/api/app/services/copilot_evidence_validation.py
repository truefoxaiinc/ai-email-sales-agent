import json
import uuid
from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.email import EmailAttachment, EmailMessage
from app.models.knowledge import KnowledgeChunk, KnowledgeSource, KnowledgeSourceStatus
from app.models.sales import SalesRequirement
from app.models.sales_copilot import SalesCopilotSession
from app.schemas.copilot_requirement_analysis import EvidenceSourceType, RequirementAnalysis, RequirementEvidence, RequirementStatus


def _aligned(excerpt: str, content: str) -> bool:
    normalized = " ".join(excerpt.casefold().split())
    haystack = " ".join(content.casefold().split())
    return len(normalized) >= 3 and normalized in haystack


async def validate_evidence(
    db: AsyncSession,
    session: SalesCopilotSession,
    evidence: RequirementEvidence,
    *,
    allow_historical: bool = False,
) -> bool:
    if evidence.organization_id != session.organization_id:
        return False
    if evidence.source_type == EvidenceSourceType.EMAIL_MESSAGE:
        message = await db.scalar(select(EmailMessage).where(
            EmailMessage.id == evidence.source_resource_id,
            EmailMessage.organization_id == session.organization_id,
            EmailMessage.thread_id == session.email_thread_id,
        ))
        return bool(message and _aligned(evidence.supporting_excerpt, message.text_body or ""))
    if evidence.source_type == EvidenceSourceType.SALES_REQUIREMENT:
        requirement = await db.scalar(select(SalesRequirement).where(
            SalesRequirement.id == evidence.source_resource_id,
            SalesRequirement.organization_id == session.organization_id,
            SalesRequirement.id == session.sales_requirement_id,
        ))
        return bool(requirement and _aligned(evidence.supporting_excerpt, json.dumps({
            "requested_items": requirement.requested_items,
            "service_requirements": requirement.service_requirements,
            "delivery_location": requirement.delivery_location,
            "budget_amount": str(requirement.budget_amount) if requirement.budget_amount is not None else None,
            "budget_currency": requirement.budget_currency,
            "special_conditions": requirement.special_conditions,
        }, default=str)))
    if evidence.source_type == EvidenceSourceType.EMAIL_ATTACHMENT:
        attachment = await db.scalar(select(EmailAttachment).join(
            EmailMessage, EmailMessage.id == EmailAttachment.email_message_id
        ).where(
            EmailAttachment.id == evidence.source_resource_id,
            EmailAttachment.organization_id == session.organization_id,
            EmailMessage.thread_id == session.email_thread_id,
        ))
        return bool(attachment and _aligned(evidence.supporting_excerpt, attachment.filename))
    if evidence.source_type == EvidenceSourceType.APPROVED_KNOWLEDGE:
        if not evidence.knowledge_source_id or not evidence.chunk_id:
            return False
        today = date.today()
        statuses = (
            (KnowledgeSourceStatus.INDEXED, KnowledgeSourceStatus.SUPERSEDED, KnowledgeSourceStatus.ARCHIVED)
            if allow_historical else (KnowledgeSourceStatus.INDEXED,)
        )
        statement = select(KnowledgeSource, KnowledgeChunk).join(
            KnowledgeChunk, KnowledgeChunk.source_id == KnowledgeSource.id
        ).where(
            KnowledgeSource.id == evidence.knowledge_source_id,
            KnowledgeChunk.id == evidence.chunk_id,
            KnowledgeSource.organization_id == session.organization_id,
            KnowledgeChunk.organization_id == session.organization_id,
            KnowledgeSource.status.in_(statuses),
            KnowledgeSource.deleted_at.is_(None),
            (
                KnowledgeSource.effective_from.is_(None)
                | KnowledgeSource.effective_until.is_(None)
                | (KnowledgeSource.effective_until >= KnowledgeSource.effective_from)
            ),
        )
        if allow_historical:
            statement = statement.where(
                (KnowledgeSource.effective_until.is_not(None) & (KnowledgeSource.effective_until < today))
                | KnowledgeSource.status.in_((KnowledgeSourceStatus.SUPERSEDED, KnowledgeSourceStatus.ARCHIVED))
            )
        else:
            statement = statement.where(
                (KnowledgeSource.effective_from.is_(None) | (KnowledgeSource.effective_from <= today)),
                (KnowledgeSource.effective_until.is_(None) | (KnowledgeSource.effective_until >= today)),
            )
        row = await db.execute(statement)
        pair = row.first()
        return bool(pair and _aligned(evidence.supporting_excerpt, pair[1].content))
    return False


async def validate_analysis_evidence(
    db: AsyncSession,
    session: SalesCopilotSession,
    analysis: RequirementAnalysis,
    *,
    allow_historical: bool = False,
) -> tuple[RequirementAnalysis, int]:
    failures = 0
    fields = [analysis.customer_objective, *analysis.requirements]
    for field in fields:
        valid = [
            item for item in field.evidence
            if item.supports_field == field.field_name
            and await validate_evidence(db, session, item, allow_historical=allow_historical)
        ]
        failures += len(field.evidence) - len(valid)
        field.evidence = valid
        if field.status == RequirementStatus.CONFIRMED and not valid:
            field.status = RequirementStatus.UNSUPPORTED
            field.value = None
            field.normalized_value = None
            field.confidence_label = "insufficient_evidence"
            field.requires_human_confirmation = True
            field.warnings.append("Claim downgraded because its citation could not be validated.")
    return analysis, failures
