import hashlib
import uuid
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.sales_copilot import CopilotRunStatus, SalesCopilotRun
from app.schemas.copilot_requirement_analysis import (
    MissingImportance,
    MissingInformationItem,
    RequirementAnalysis,
    RequirementStatus,
)
from app.services.audit import add_audit_log
from app.services.copilot_session_service import get_session

IMPORTANCE_ORDER = {
    MissingImportance.REQUIRED: 0,
    MissingImportance.IMPORTANT: 1,
    MissingImportance.OPTIONAL: 2,
}

DEFAULTS = {
    "quantity": (MissingImportance.REQUIRED, True, True, "Could you confirm the required quantity?"),
    "product_name_or_category": (MissingImportance.REQUIRED, True, True, "Which product or product category do you require?"),
    "operating_temperature": (MissingImportance.IMPORTANT, True, True, "Could you confirm the required operating temperature range?"),
    "environment": (MissingImportance.IMPORTANT, True, True, "Will the product be used indoors or outdoors, and under what environmental conditions?"),
    "delivery_location": (MissingImportance.IMPORTANT, False, True, "Could you confirm the delivery location?"),
    "required_delivery_date": (MissingImportance.IMPORTANT, False, True, "What delivery date do you require?"),
}


def detect_missing_information(analysis: RequirementAnalysis) -> list[MissingInformationItem]:
    confirmed = {
        field.field_name.casefold()
        for field in [analysis.customer_objective, *analysis.requirements]
        if field.status == RequirementStatus.CONFIRMED
    }
    items: dict[str, MissingInformationItem] = {}
    for item in analysis.missing_information:
        key = item.field_name.casefold()
        if key not in confirmed:
            items[key] = item
    for field in analysis.requirements:
        key = field.field_name.casefold()
        if field.status != RequirementStatus.MISSING or key in confirmed or key in items:
            continue
        importance, blocks_product, blocks_quote, question = DEFAULTS.get(
            key, (MissingImportance.OPTIONAL, False, False, f"Could you confirm the {field.field_name.replace('_', ' ')}?")
        )
        items[key] = MissingInformationItem(
            field_name=field.field_name,
            importance=importance,
            reason="This information is not supported by the available evidence.",
            suggested_customer_question=question,
            blocks_product_search=blocks_product,
            blocks_quotation=blocks_quote,
            related_evidence=[],
            requires_human_review=True,
        )
    return sorted(items.values(), key=lambda item: (IMPORTANCE_ORDER[item.importance], item.field_name.casefold()))


async def run_missing_information(
    db: AsyncSession, organization_id: uuid.UUID, user_id: uuid.UUID, session_id: uuid.UUID
) -> tuple[SalesCopilotRun, list[MissingInformationItem]]:
    await get_session(db, organization_id, session_id)
    source_run = await db.scalar(select(SalesCopilotRun).where(
        SalesCopilotRun.organization_id == organization_id,
        SalesCopilotRun.session_id == session_id,
        SalesCopilotRun.run_type == "requirement_analysis",
        SalesCopilotRun.status.in_((CopilotRunStatus.COMPLETED, CopilotRunStatus.COMPLETED_WITH_WARNINGS)),
    ).order_by(SalesCopilotRun.created_at.desc()))
    if source_run is None:
        raise HTTPException(409, "Run requirement analysis before detecting missing information")
    fingerprint = hashlib.sha256(f"missing_information:{source_run.id}".encode()).hexdigest()
    existing = await db.scalar(select(SalesCopilotRun).where(
        SalesCopilotRun.organization_id == organization_id,
        SalesCopilotRun.session_id == session_id,
        SalesCopilotRun.run_type == "missing_information",
        SalesCopilotRun.request_fingerprint == fingerprint,
    ))
    if existing:
        return existing, [MissingInformationItem.model_validate(item) for item in existing.structured_output_json.get("missing_information", [])]
    analysis = RequirementAnalysis.model_validate(source_run.structured_output_json)
    items = detect_missing_information(analysis)
    run = SalesCopilotRun(
        organization_id=organization_id, session_id=session_id, run_type="missing_information",
        request_fingerprint=fingerprint, status=CopilotRunStatus.COMPLETED,
        requested_by_user_id=user_id, model="deterministic", prompt_version="phase7-missing-information-v1",
        input_summary_json={"requirement_analysis_run_id": str(source_run.id)},
        structured_output_json={"missing_information": [item.model_dump(mode="json") for item in items]},
        validation_result_json={"valid": True, "duplicate_questions_removed": True},
        evidence_json=[e.model_dump(mode="json") for item in items for e in item.related_evidence],
        token_usage_json={}, latency_ms=0, completed_at=datetime.now(timezone.utc),
    )
    db.add(run)
    await db.flush()
    add_audit_log(db, organization_id, user_id, "copilot_missing_information_started", "sales_copilot_run", run.id, {"session_id": str(session_id)})
    add_audit_log(db, organization_id, user_id, "copilot_missing_information_completed", "sales_copilot_run", run.id, {"missing_count": len(items)})
    await db.commit()
    await db.refresh(run)
    return run, items
