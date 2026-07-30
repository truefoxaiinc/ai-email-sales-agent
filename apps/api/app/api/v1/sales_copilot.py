import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.models.sales_copilot import (
    CopilotRecommendationStatus,
    CopilotSessionStatus,
    SalesCopilotRecommendation,
    SalesCopilotRun,
    SalesCopilotSession,
)
from app.models.user import User
from app.schemas.sales_copilot import (
    CopilotRecommendationRead,
    CopilotRunRead,
    CopilotSessionCreate,
    CopilotSessionRead,
    CopilotSessionUpdate,
    CopilotWorkspaceRead,
    RecommendationReject,
)
from app.services.audit import add_audit_log
from app.services.copilot_session_service import get_session, validate_session_links
from app.integrations.ai import create_ai_provider
from app.schemas.copilot_requirement_analysis import (
    CopilotAnalysisOptions,
    MissingInformationResponse,
    RequirementAnalysisResponse,
)
from app.services.copilot_missing_information import run_missing_information
from app.services.copilot_requirement_analysis import analyze_requirements
from app.schemas.copilot_product_retrieval import (
    ProductCandidateRunResponse,
    ProductRetrievalOptions,
    ProductRetrievalResponse,
    ProductRetrievalResult,
)
from app.services.copilot_product_retrieval import retrieve_products
from app.schemas.copilot_apply_actions import CopilotApplyRequest, CopilotApplyResult
from app.services.copilot_apply_actions import apply_recommendation, get_action
from app.models.customer import Customer
from app.models.email import AuditLog, EmailThread
from app.models.quote import Quote
from app.models.sales import SalesRequirement
from app.models.sales_copilot import SalesCopilotAction

router = APIRouter(prefix="/copilot", tags=["sales-copilot"])


@router.get("/sessions/{session_id}/workspace", response_model=CopilotWorkspaceRead)
async def read_copilot_workspace(
    session_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    session = await get_session(db, user.organization_id, session_id)
    runs = list((await db.scalars(select(SalesCopilotRun).where(
        SalesCopilotRun.organization_id == user.organization_id,
        SalesCopilotRun.session_id == session.id,
    ).order_by(SalesCopilotRun.created_at.desc()))).all())
    recommendations = list((await db.scalars(select(SalesCopilotRecommendation).where(
        SalesCopilotRecommendation.organization_id == user.organization_id,
        SalesCopilotRecommendation.session_id == session.id,
    ).order_by(SalesCopilotRecommendation.created_at.desc()))).all())
    actions = list((await db.scalars(select(SalesCopilotAction).where(
        SalesCopilotAction.organization_id == user.organization_id,
        SalesCopilotAction.session_id == session.id,
    ).order_by(SalesCopilotAction.created_at.desc()))).all())
    audits = list((await db.scalars(select(AuditLog).where(
        AuditLog.organization_id == user.organization_id,
        AuditLog.action.like("copilot_%"),
        (
            (AuditLog.entity_id == session.id)
            | AuditLog.entity_id.in_([item.id for item in runs] or [uuid.UUID(int=0)])
            | AuditLog.entity_id.in_([item.id for item in recommendations] or [uuid.UUID(int=0)])
            | AuditLog.entity_id.in_([item.id for item in actions] or [uuid.UUID(int=0)])
        ),
    ).order_by(AuditLog.created_at.asc()))).all())

    customer = await db.scalar(select(Customer).where(
        Customer.id == session.customer_id,
        Customer.organization_id == user.organization_id,
    )) if session.customer_id else None
    thread = await db.scalar(select(EmailThread).where(
        EmailThread.id == session.email_thread_id,
        EmailThread.organization_id == user.organization_id,
    )) if session.email_thread_id else None
    requirement = await db.scalar(select(SalesRequirement).where(
        SalesRequirement.id == session.sales_requirement_id,
        SalesRequirement.organization_id == user.organization_id,
    )) if session.sales_requirement_id else None
    quote = await db.scalar(select(Quote).where(
        Quote.id == session.quotation_id,
        Quote.organization_id == user.organization_id,
    )) if session.quotation_id else None
    return CopilotWorkspaceRead(
        session=session,
        linked_resources={
            "customer": {"label": customer.company_name, "type": "customer"} if customer else None,
            "email_thread": {"label": thread.subject or "Email thread", "type": "email_thread"} if thread else None,
            "sales_requirement": {
                "label": f"{requirement.enquiry_type.value.replace('_', ' ').title()} requirement",
                "type": "sales_requirement",
            } if requirement else None,
            "quotation": {"label": quote.quote_number, "type": "quotation"} if quote else None,
        },
        runs=runs,
        recommendations=recommendations,
        actions=[
            {
                "id": str(item.id),
                "status": item.status.value,
                "action_type": item.action_type,
                "created_at": item.created_at,
                "executed_at": item.executed_at,
                "result": item.result_payload_json if item.status.value == "executed" else {},
            }
            for item in actions
        ],
        audit_timeline=[
            {"event": item.action, "created_at": item.created_at}
            for item in audits
        ],
    )


@router.post("/recommendations/{recommendation_id}/apply", response_model=CopilotApplyResult)
async def apply_copilot_recommendation(
    recommendation_id: uuid.UUID,
    payload: CopilotApplyRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await apply_recommendation(
        db, user.organization_id, user.id, recommendation_id, payload
    )


@router.get("/actions/{action_id}", response_model=CopilotApplyResult)
async def read_copilot_action(
    action_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    action = await get_action(db, user.organization_id, action_id)
    if action.status.value != "executed" or not action.result_payload_json:
        raise HTTPException(409, "Copilot action has not completed")
    return CopilotApplyResult.model_validate(action.result_payload_json)


@router.post("/sessions/{session_id}/retrieve-products", response_model=ProductRetrievalResponse)
async def retrieve_session_products(
    session_id: uuid.UUID,
    options: ProductRetrievalOptions,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    run, result, recommendations = await retrieve_products(
        db, user.organization_id, user.id, session_id, options
    )
    return ProductRetrievalResponse(
        session_id=session_id,
        run_id=run.id,
        status=run.status.value,
        result=result,
        recommendation_ids=[item.id for item in recommendations],
    )


@router.get("/runs/{run_id}/product-candidates", response_model=ProductCandidateRunResponse)
async def read_product_candidates(
    run_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    run = await db.scalar(select(SalesCopilotRun).where(
        SalesCopilotRun.id == run_id,
        SalesCopilotRun.organization_id == user.organization_id,
        SalesCopilotRun.run_type == "product_retrieval",
    ))
    if run is None:
        raise HTTPException(404, "Product retrieval run not found")
    return ProductCandidateRunResponse(
        run_id=run.id,
        session_id=run.session_id,
        status=run.status.value,
        result=ProductRetrievalResult.model_validate(run.structured_output_json),
        created_at=run.created_at,
    )


@router.post("/sessions/{session_id}/analyze-requirements", response_model=RequirementAnalysisResponse)
async def analyze_session_requirements(
    session_id: uuid.UUID,
    options: CopilotAnalysisOptions,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    provider = create_ai_provider()
    try:
        run, analysis, recommendation = await analyze_requirements(
            db, user.organization_id, user.id, session_id, options, provider
        )
    finally:
        await provider.close()
    return RequirementAnalysisResponse(
        session_id=session_id, run_id=run.id, status=run.status.value,
        analysis=analysis, recommendation_id=recommendation.id if recommendation else None,
        warnings=analysis.warnings,
    )


@router.post("/sessions/{session_id}/detect-missing-information", response_model=MissingInformationResponse)
async def detect_session_missing_information(
    session_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    run, items = await run_missing_information(db, user.organization_id, user.id, session_id)
    return MissingInformationResponse(
        session_id=session_id, run_id=run.id, status=run.status.value,
        missing_information=items, warnings=[],
    )


@router.post("/sessions", response_model=CopilotSessionRead, status_code=201)
async def create_session(payload: CopilotSessionCreate, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    await validate_session_links(db, user.organization_id, payload)
    session = SalesCopilotSession(
        organization_id=user.organization_id,
        created_by_user_id=user.id,
        status=CopilotSessionStatus.ACTIVE,
        model="advisory",
        prompt_version="phase7-v1",
        context_snapshot_json={},
        **payload.model_dump(),
    )
    db.add(session)
    await db.flush()
    add_audit_log(db, user.organization_id, user.id, "copilot_session_created", "sales_copilot_session", session.id, {"linked_context": any((payload.customer_id, payload.email_thread_id, payload.sales_requirement_id, payload.quotation_id))})
    await db.commit()
    await db.refresh(session)
    return session


@router.get("/sessions", response_model=list[CopilotSessionRead])
async def list_sessions(status: CopilotSessionStatus | None = None, limit: int = Query(50, ge=1, le=100), user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    statement = select(SalesCopilotSession).where(SalesCopilotSession.organization_id == user.organization_id)
    if status is not None:
        statement = statement.where(SalesCopilotSession.status == status)
    return list((await db.scalars(statement.order_by(SalesCopilotSession.updated_at.desc()).limit(limit))).all())


@router.get("/sessions/{session_id}", response_model=CopilotSessionRead)
async def read_session(session_id: uuid.UUID, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return await get_session(db, user.organization_id, session_id)


@router.patch("/sessions/{session_id}", response_model=CopilotSessionRead)
async def update_session(session_id: uuid.UUID, payload: CopilotSessionUpdate, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    session = await get_session(db, user.organization_id, session_id)
    if session.status in (CopilotSessionStatus.COMPLETED, CopilotSessionStatus.ARCHIVED):
        raise HTTPException(409, "Closed Copilot sessions cannot be edited")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(session, field, value)
    add_audit_log(db, user.organization_id, user.id, "copilot_session_updated", "sales_copilot_session", session.id, {"fields": sorted(payload.model_fields_set)})
    await db.commit()
    await db.refresh(session)
    return session


@router.post("/sessions/{session_id}/complete", response_model=CopilotSessionRead)
async def complete_session(session_id: uuid.UUID, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    session = await get_session(db, user.organization_id, session_id)
    if session.status == CopilotSessionStatus.ARCHIVED:
        raise HTTPException(409, "Archived session cannot be completed")
    session.status = CopilotSessionStatus.COMPLETED
    session.completed_at = datetime.now(timezone.utc)
    add_audit_log(db, user.organization_id, user.id, "copilot_session_completed", "sales_copilot_session", session.id)
    await db.commit()
    await db.refresh(session)
    return session


@router.post("/sessions/{session_id}/archive", response_model=CopilotSessionRead)
async def archive_session(session_id: uuid.UUID, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    session = await get_session(db, user.organization_id, session_id)
    session.status = CopilotSessionStatus.ARCHIVED
    session.archived_at = datetime.now(timezone.utc)
    add_audit_log(db, user.organization_id, user.id, "copilot_session_archived", "sales_copilot_session", session.id)
    await db.commit()
    await db.refresh(session)
    return session


@router.get("/sessions/{session_id}/runs/{run_id}", response_model=CopilotRunRead)
async def read_run(session_id: uuid.UUID, run_id: uuid.UUID, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    await get_session(db, user.organization_id, session_id)
    run = await db.scalar(select(SalesCopilotRun).where(SalesCopilotRun.id == run_id, SalesCopilotRun.session_id == session_id, SalesCopilotRun.organization_id == user.organization_id))
    if run is None:
        raise HTTPException(404, "Copilot run not found")
    return run


@router.get("/sessions/{session_id}/recommendations", response_model=list[CopilotRecommendationRead])
async def list_recommendations(session_id: uuid.UUID, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    await get_session(db, user.organization_id, session_id)
    return list((await db.scalars(select(SalesCopilotRecommendation).where(SalesCopilotRecommendation.session_id == session_id, SalesCopilotRecommendation.organization_id == user.organization_id).order_by(SalesCopilotRecommendation.created_at.desc()))).all())


async def _recommendation(db: AsyncSession, organization_id: uuid.UUID, recommendation_id: uuid.UUID) -> SalesCopilotRecommendation:
    result = await db.scalar(select(SalesCopilotRecommendation).where(SalesCopilotRecommendation.id == recommendation_id, SalesCopilotRecommendation.organization_id == organization_id))
    if result is None:
        raise HTTPException(404, "Copilot recommendation not found")
    return result


@router.post("/recommendations/{recommendation_id}/accept", response_model=CopilotRecommendationRead)
async def accept_recommendation(recommendation_id: uuid.UUID, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    recommendation = await _recommendation(db, user.organization_id, recommendation_id)
    if recommendation.status != CopilotRecommendationStatus.PENDING_REVIEW:
        raise HTTPException(409, "Recommendation is not awaiting review")
    recommendation.status = CopilotRecommendationStatus.ACCEPTED
    recommendation.reviewed_by_user_id = user.id
    recommendation.reviewed_at = datetime.now(timezone.utc)
    add_audit_log(db, user.organization_id, user.id, "copilot_recommendation_accepted", "sales_copilot_recommendation", recommendation.id, {
        "session_id": str(recommendation.session_id), "run_id": str(recommendation.run_id),
        "status": recommendation.status.value, "applied": False,
    })
    await db.commit()
    await db.refresh(recommendation)
    return recommendation


@router.post("/recommendations/{recommendation_id}/reject", response_model=CopilotRecommendationRead)
async def reject_recommendation(recommendation_id: uuid.UUID, payload: RecommendationReject, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    recommendation = await _recommendation(db, user.organization_id, recommendation_id)
    if recommendation.status not in (CopilotRecommendationStatus.DRAFT, CopilotRecommendationStatus.PENDING_REVIEW):
        raise HTTPException(409, "Recommendation can no longer be rejected")
    recommendation.status = CopilotRecommendationStatus.REJECTED
    recommendation.rejection_reason = payload.reason
    recommendation.reviewed_by_user_id = user.id
    recommendation.reviewed_at = datetime.now(timezone.utc)
    add_audit_log(db, user.organization_id, user.id, "copilot_recommendation_rejected", "sales_copilot_recommendation", recommendation.id)
    await db.commit()
    await db.refresh(recommendation)
    return recommendation
