import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, require_roles
from app.api.v1.ai_email import get_ai_provider, latest_analysis, tenant_message
from app.db.session import get_db
from app.integrations.ai import AIProvider, AIProviderError
from app.models.email import MessageDirection
from app.models.sales import SalesRequirement, SalesRequirementStatus
from app.models.user import User, UserRole
from app.schemas.ai import AIReplyResponse
from app.schemas.sales import ExtractSalesRequirementsRequest, RejectSalesRequirementRequest, SalesRequirementResponse, SalesRequirementUpdate
from app.services.ai_analysis import add_usage
from app.services.audit import add_audit_log
from app.services.sales_requirements import calculated_missing_fields, determine_readiness, extract_sales_requirements, generate_clarification_draft, validate_review
from app.schemas.knowledge import KnowledgeSearchRequest, KnowledgeSearchResponse
from app.services.knowledge_retrieval import search_knowledge

router = APIRouter(tags=["sales-requirements"])
EDITORS = (UserRole.ADMIN, UserRole.SALES_MANAGER, UserRole.SALES_AGENT)
REVIEWERS = (UserRole.ADMIN, UserRole.SALES_MANAGER, UserRole.REVIEWER)


async def tenant_requirement(db: AsyncSession, organization_id: uuid.UUID, requirement_id: uuid.UUID, lock: bool = False) -> SalesRequirement:
    query = select(SalesRequirement).where(SalesRequirement.id == requirement_id, SalesRequirement.organization_id == organization_id)
    if lock:
        query = query.with_for_update()
    requirement = await db.scalar(query)
    if not requirement:
        raise HTTPException(status_code=404, detail="Sales requirement not found")
    return requirement


@router.post("/sales-requirements/{requirement_id}/knowledge/search", response_model=KnowledgeSearchResponse)
async def search_requirement_knowledge(
    requirement_id: uuid.UUID,
    payload: KnowledgeSearchRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> KnowledgeSearchResponse:
    await tenant_requirement(db, user.organization_id, requirement_id)
    return await search_knowledge(db, user.organization_id, user.id, payload)


@router.post("/ai/email/messages/{message_id}/extract-sales-requirements", response_model=SalesRequirementResponse)
async def extract_requirements(
    message_id: uuid.UUID,
    payload: ExtractSalesRequirementsRequest = ExtractSalesRequirementsRequest(),
    user: User = Depends(require_roles(*EDITORS)),
    db: AsyncSession = Depends(get_db),
    provider: AIProvider = Depends(get_ai_provider),
) -> SalesRequirement:
    message = await tenant_message(db, user.organization_id, message_id, lock=True)
    if message.direction != MessageDirection.INCOMING:
        raise HTTPException(status_code=422, detail="Only incoming messages can have requirements extracted")
    analysis = await latest_analysis(db, user.organization_id, message_id=message.id)
    if not analysis:
        raise HTTPException(status_code=409, detail="A completed sales analysis is required")
    organization_id, user_id, source_message_id = user.organization_id, user.id, message.id
    try:
        return await extract_sales_requirements(db, message, analysis, user_id, provider, payload.force)
    except AIProviderError as error:
        await db.rollback()
        add_usage(db, organization_id, user_id, "extract_sales_requirements", provider, None, None, False, type(error).__name__)
        add_audit_log(db, organization_id, user_id, "sales_requirements_extraction_failed", "email_message", source_message_id, {"error_type": type(error).__name__})
        await db.commit()
        raise HTTPException(status_code=503, detail=str(error)) from error
    except (ValidationError, ValueError) as error:
        await db.rollback()
        add_audit_log(db, organization_id, user_id, "sales_requirements_extraction_failed", "email_message", source_message_id, {"error_type": type(error).__name__})
        await db.commit()
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.get("/sales-requirements/{requirement_id}", response_model=SalesRequirementResponse)
async def get_requirement(requirement_id: uuid.UUID, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> SalesRequirement:
    return await tenant_requirement(db, user.organization_id, requirement_id)


@router.get("/email/messages/{message_id}/sales-requirements", response_model=list[SalesRequirementResponse])
async def list_message_requirements(message_id: uuid.UUID, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> list[SalesRequirement]:
    await tenant_message(db, user.organization_id, message_id)
    return list((await db.scalars(select(SalesRequirement).where(
        SalesRequirement.organization_id == user.organization_id,
        SalesRequirement.email_message_id == message_id,
    ).order_by(SalesRequirement.created_at.desc()))).all())


@router.patch("/sales-requirements/{requirement_id}", response_model=SalesRequirementResponse)
async def update_requirement(
    requirement_id: uuid.UUID,
    payload: SalesRequirementUpdate,
    user: User = Depends(require_roles(*EDITORS)),
    db: AsyncSession = Depends(get_db),
) -> SalesRequirement:
    requirement = await tenant_requirement(db, user.organization_id, requirement_id, lock=True)
    if requirement.status == SalesRequirementStatus.REJECTED:
        raise HTTPException(status_code=409, detail="Rejected requirements cannot be edited")
    values = payload.model_dump(exclude_unset=True, mode="json")
    if "requested_delivery_date" in values:
        values["requested_delivery_date"] = payload.requested_delivery_date
    if "budget_amount" in values:
        values["budget_amount"] = payload.budget_amount
    for key, value in values.items():
        setattr(requirement, key, value)
    if requirement.budget_amount is not None and not requirement.budget_currency:
        raise HTTPException(status_code=422, detail="Currency is required when budget is provided")
    requirement.missing_fields = calculated_missing_fields(requirement)
    requirement.quotation_readiness = determine_readiness(requirement)
    requirement.status = SalesRequirementStatus.EDITED
    requirement.reviewed_by_user_id = None
    requirement.reviewed_at = None
    add_audit_log(db, user.organization_id, user.id, "sales_requirements_edited", "sales_requirement", requirement.id, {"changed_fields": sorted(values)})
    await db.commit()
    await db.refresh(requirement)
    return requirement


@router.post("/sales-requirements/{requirement_id}/review", response_model=SalesRequirementResponse)
async def review_requirement(requirement_id: uuid.UUID, user: User = Depends(require_roles(*REVIEWERS)), db: AsyncSession = Depends(get_db)) -> SalesRequirement:
    requirement = await tenant_requirement(db, user.organization_id, requirement_id, lock=True)
    if requirement.status == SalesRequirementStatus.REJECTED:
        raise HTTPException(status_code=409, detail="Rejected requirements cannot be reviewed")
    try:
        validate_review(requirement)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    requirement.status = SalesRequirementStatus.REVIEWED
    requirement.reviewed_by_user_id = user.id
    requirement.reviewed_at = datetime.now(UTC)
    add_audit_log(db, user.organization_id, user.id, "sales_requirements_reviewed", "sales_requirement", requirement.id)
    await db.commit()
    await db.refresh(requirement)
    return requirement


@router.post("/sales-requirements/{requirement_id}/reject", response_model=SalesRequirementResponse)
async def reject_requirement(
    requirement_id: uuid.UUID,
    payload: RejectSalesRequirementRequest,
    user: User = Depends(require_roles(*REVIEWERS)),
    db: AsyncSession = Depends(get_db),
) -> SalesRequirement:
    requirement = await tenant_requirement(db, user.organization_id, requirement_id, lock=True)
    requirement.status = SalesRequirementStatus.REJECTED
    requirement.reviewed_by_user_id = user.id
    requirement.reviewed_at = datetime.now(UTC)
    add_audit_log(db, user.organization_id, user.id, "sales_requirements_rejected", "sales_requirement", requirement.id, {"reason": payload.reason})
    await db.commit()
    await db.refresh(requirement)
    return requirement


@router.post("/sales-requirements/{requirement_id}/generate-clarification-draft", response_model=AIReplyResponse, status_code=201)
async def create_clarification_draft(
    requirement_id: uuid.UUID,
    user: User = Depends(require_roles(*EDITORS)),
    db: AsyncSession = Depends(get_db),
):
    requirement = await tenant_requirement(db, user.organization_id, requirement_id, lock=True)
    try:
        return await generate_clarification_draft(db, requirement, user.id)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
