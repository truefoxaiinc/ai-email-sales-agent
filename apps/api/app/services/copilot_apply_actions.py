import time
import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from fastapi import HTTPException
from fastapi.encoders import jsonable_encoder
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.customer import Customer
from app.models.knowledge import KnowledgeSource, KnowledgeSourceStatus
from app.models.product import Product
from app.models.quote import Quote, QuoteItem, QuoteStatus
from app.models.sales import SalesRequirement
from app.models.sales_copilot import (
    CopilotActionStatus,
    CopilotRecommendationStatus,
    CopilotSessionStatus,
    SalesCopilotAction,
    SalesCopilotRecommendation,
    SalesCopilotRun,
    SalesCopilotSession,
)
from app.schemas.copilot_apply_actions import (
    CopilotApplyActionType,
    CopilotApplyRequest,
    CopilotApplyResult,
)
from app.schemas.copilot_product_retrieval import ProductCandidate
from app.schemas.copilot_requirement_analysis import (
    EvidenceSourceType,
    RequirementAnalysis,
    RequirementEvidence,
)
from app.schemas.customer import CustomerUpdate
from app.schemas.sales import SalesRequirementUpdate
from app.services.audit import add_audit_log
from app.services.copilot_evidence_validation import validate_evidence
from app.services.copilot_product_retrieval import validate_candidate_evidence
from app.services.quote_calculation import calculate_quote

OPEN_SESSION_STATUSES = (CopilotSessionStatus.ACTIVE, CopilotSessionStatus.AWAITING_REVIEW)
REQUIREMENT_FIELDS = {
    "customer_name", "company_name", "customer_phone", "requested_items",
    "service_requirements", "delivery_location", "delivery_postcode",
    "requested_delivery_date", "budget_amount", "budget_currency",
    "payment_terms_requested", "installation_required", "warranty_requested",
    "special_conditions", "missing_fields", "ambiguities",
}


def _utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def _stale(updated_at: datetime | None, recommendation: SalesCopilotRecommendation) -> bool:
    return bool(updated_at and _utc(updated_at) > _utc(recommendation.created_at))


def _result(action: SalesCopilotAction) -> CopilotApplyResult:
    return CopilotApplyResult.model_validate(action.result_payload_json)


async def get_action(
    db: AsyncSession, organization_id: uuid.UUID, action_id: uuid.UUID
) -> SalesCopilotAction:
    action = await db.scalar(select(SalesCopilotAction).where(
        SalesCopilotAction.id == action_id,
        SalesCopilotAction.organization_id == organization_id,
    ))
    if action is None:
        raise HTTPException(404, "Copilot action not found")
    return action


async def _validate_evidence(
    db: AsyncSession,
    session: SalesCopilotSession,
    recommendation: SalesCopilotRecommendation,
    product: Product | None,
    candidate: ProductCandidate | None,
) -> None:
    if candidate and product and not validate_candidate_evidence(
        candidate, product, session.organization_id
    ):
        raise HTTPException(409, "Recommendation evidence is no longer valid")
    for raw in recommendation.evidence_json:
        item = RequirementEvidence.model_validate(raw)
        if item.source_type == EvidenceSourceType.STRUCTURED_PRODUCT:
            if not product or item.source_resource_id != product.id:
                raise HTTPException(409, "Recommendation evidence is no longer valid")
            continue
        if not await validate_evidence(db, session, item):
            raise HTTPException(409, "Recommendation evidence is no longer valid")
        if item.source_type == EvidenceSourceType.APPROVED_KNOWLEDGE:
            source = await db.scalar(select(KnowledgeSource).where(
                KnowledgeSource.id == item.knowledge_source_id,
                KnowledgeSource.organization_id == session.organization_id,
            ))
            if (
                source is None
                or source.status != KnowledgeSourceStatus.INDEXED
                or source.deleted_at is not None
                or _stale(source.updated_at, recommendation)
            ):
                raise HTTPException(409, "Recommendation knowledge evidence is stale")


def _product_candidate(recommendation: SalesCopilotRecommendation) -> ProductCandidate:
    if recommendation.recommendation_type != "product_candidate" or not recommendation.assumptions_json:
        raise HTTPException(409, "Recommendation does not contain an applicable product")
    try:
        return ProductCandidate.model_validate(recommendation.assumptions_json[0])
    except Exception as error:
        raise HTTPException(409, "Product recommendation payload is invalid") from error


async def _requirement_changes(
    run: SalesCopilotRun,
) -> dict[str, Any]:
    try:
        analysis = RequirementAnalysis.model_validate(run.structured_output_json)
    except Exception as error:
        raise HTTPException(409, "Requirement recommendation payload is invalid") from error
    changes = {
        field.field_name: field.normalized_value if field.normalized_value is not None else field.value
        for field in analysis.requirements
        if field.requires_human_confirmation
        and field.value is not None
        and field.field_name in REQUIREMENT_FIELDS
    }
    if not changes:
        raise HTTPException(409, "Recommendation has no supported requirement fields to apply")
    return SalesRequirementUpdate.model_validate(changes).model_dump(
        mode="python", exclude_unset=True
    )


async def apply_recommendation(
    db: AsyncSession,
    organization_id: uuid.UUID,
    user_id: uuid.UUID,
    recommendation_id: uuid.UUID,
    payload: CopilotApplyRequest,
) -> CopilotApplyResult:
    existing = await db.scalar(select(SalesCopilotAction).where(
        SalesCopilotAction.organization_id == organization_id,
        SalesCopilotAction.idempotency_key == payload.idempotency_key,
    ))
    request_json = payload.model_dump(mode="json")
    if existing:
        if (
            existing.recommendation_id != recommendation_id
            or existing.action_type != payload.action_type.value
            or existing.request_payload_json != request_json
        ):
            raise HTTPException(409, "Idempotency key was already used for another request")
        add_audit_log(db, organization_id, user_id, "copilot_duplicate_apply_prevented", "sales_copilot_action", existing.id, {
            "session_id": str(existing.session_id), "recommendation_id": str(recommendation_id),
            "action_id": str(existing.id),
        })
        await db.commit()
        return _result(existing)

    recommendation = await db.scalar(select(SalesCopilotRecommendation).where(
        SalesCopilotRecommendation.id == recommendation_id,
        SalesCopilotRecommendation.organization_id == organization_id,
    ).with_for_update())
    if recommendation is None:
        raise HTTPException(404, "Copilot recommendation not found")
    session = await db.scalar(select(SalesCopilotSession).where(
        SalesCopilotSession.id == recommendation.session_id,
        SalesCopilotSession.organization_id == organization_id,
    ).with_for_update())
    if session is None:
        raise HTTPException(404, "Copilot session not found")
    session_id = session.id
    if session.status not in OPEN_SESSION_STATUSES:
        add_audit_log(db, organization_id, user_id, "copilot_stale_recommendation_detected", "sales_copilot_recommendation", recommendation.id, {
            "session_id": str(session.id), "reason": "session_closed",
        })
        await db.commit()
        raise HTTPException(409, "Recommendation is stale because the session is closed")
    if recommendation.status == CopilotRecommendationStatus.APPLIED:
        prior = await db.scalar(select(SalesCopilotAction).where(
            SalesCopilotAction.organization_id == organization_id,
            SalesCopilotAction.recommendation_id == recommendation.id,
            SalesCopilotAction.status == CopilotActionStatus.EXECUTED,
        ).order_by(SalesCopilotAction.created_at.desc()))
        if prior and prior.request_payload_json == request_json:
            add_audit_log(db, organization_id, user_id, "copilot_duplicate_apply_prevented", "sales_copilot_action", prior.id, {
                "session_id": str(session.id), "recommendation_id": str(recommendation.id),
                "action_id": str(prior.id),
            })
            await db.commit()
            return _result(prior)
        raise HTTPException(409, "Recommendation has already been applied")
    if recommendation.status != CopilotRecommendationStatus.ACCEPTED:
        raise HTTPException(409, "Recommendation must be accepted before application")

    action = SalesCopilotAction(
        organization_id=organization_id,
        session_id=session.id,
        recommendation_id=recommendation.id,
        action_type=payload.action_type.value,
        status=CopilotActionStatus.CONFIRMED,
        requested_by_user_id=user_id,
        confirmed_by_user_id=user_id,
        request_payload_json=request_json,
        result_payload_json={},
        idempotency_key=payload.idempotency_key,
        confirmed_at=datetime.now(UTC),
    )
    db.add(action)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        duplicate = await db.scalar(select(SalesCopilotAction).where(
            SalesCopilotAction.organization_id == organization_id,
            SalesCopilotAction.idempotency_key == payload.idempotency_key,
        ))
        if duplicate and duplicate.recommendation_id == recommendation_id:
            add_audit_log(db, organization_id, user_id, "copilot_duplicate_apply_prevented", "sales_copilot_action", duplicate.id, {
                "session_id": str(duplicate.session_id), "recommendation_id": str(recommendation_id),
                "action_id": str(duplicate.id),
            })
            await db.commit()
            return _result(duplicate)
        raise HTTPException(409, "Duplicate apply request")

    started = time.perf_counter()
    add_audit_log(db, organization_id, user_id, "copilot_apply_started", "sales_copilot_action", action.id, {
        "session_id": str(session.id), "recommendation_id": str(recommendation.id),
        "action_id": str(action.id), "action_type": payload.action_type.value,
    })
    try:
        run = await db.scalar(select(SalesCopilotRun).where(
            SalesCopilotRun.id == recommendation.run_id,
            SalesCopilotRun.organization_id == organization_id,
            SalesCopilotRun.session_id == session.id,
        ).with_for_update())
        if run is None:
            raise HTTPException(409, "Recommendation source run no longer exists")

        product: Product | None = None
        candidate: ProductCandidate | None = None
        if payload.action_type in (
            CopilotApplyActionType.APPLY_SELECTED_PRODUCT,
            CopilotApplyActionType.ADD_QUOTATION_LINE,
        ):
            candidate = _product_candidate(recommendation)
            product = await db.scalar(select(Product).where(
                Product.id == candidate.product_id,
                Product.organization_id == organization_id,
                Product.is_active.is_(True),
            ).with_for_update())
            if product is None:
                raise HTTPException(409, "Recommended product is no longer available")
            if _stale(product.updated_at, recommendation):
                raise HTTPException(409, "Recommended product has changed; regenerate recommendation")

        await _validate_evidence(db, session, recommendation, product, candidate)
        warnings: list[str] = []
        before: dict[str, Any]
        after: dict[str, Any]
        applied_fields: list[str]

        if payload.action_type == CopilotApplyActionType.UPDATE_SALES_REQUIREMENT:
            if recommendation.recommendation_type != "requirement_update" or session.sales_requirement_id is None:
                raise HTTPException(409, "Recommendation is not linked to a sales requirement")
            target = await db.scalar(select(SalesRequirement).where(
                SalesRequirement.id == session.sales_requirement_id,
                SalesRequirement.organization_id == organization_id,
            ).with_for_update())
            if target is None:
                raise HTTPException(409, "Linked sales requirement no longer exists")
            if _stale(target.updated_at, recommendation):
                raise HTTPException(409, "Sales requirement changed; regenerate recommendation")
            changes = await _requirement_changes(run)
            before = {key: jsonable_encoder(getattr(target, key)) for key in changes}
            for key, value in changes.items():
                setattr(target, key, value)
            await db.flush()
            after = {key: jsonable_encoder(getattr(target, key)) for key in changes}
            applied_fields = sorted(changes)
            entity_type, entity_id = "sales_requirement", target.id

        elif payload.action_type == CopilotApplyActionType.APPLY_SELECTED_PRODUCT:
            if session.sales_requirement_id is None or product is None or candidate is None:
                raise HTTPException(409, "Session is not linked to a sales requirement")
            target = await db.scalar(select(SalesRequirement).where(
                SalesRequirement.id == session.sales_requirement_id,
                SalesRequirement.organization_id == organization_id,
            ).with_for_update())
            if target is None:
                raise HTTPException(409, "Linked sales requirement no longer exists")
            if _stale(target.updated_at, recommendation):
                raise HTTPException(409, "Sales requirement changed; regenerate recommendation")
            before_items = list(target.requested_items)
            selected = {
                "raw_description": candidate.compatibility_summary,
                "product_name": product.name,
                "sku": product.sku,
                "quantity": str(payload.quantity),
                "unit": (payload.unit or product.unit).strip().lower(),
                "specifications": {},
                "customer_notes": "Human-confirmed Copilot product selection",
            }
            target.requested_items = [*before_items, selected]
            await db.flush()
            before, after = {"requested_items": before_items}, {"requested_items": target.requested_items}
            applied_fields = ["requested_items"]
            entity_type, entity_id = "sales_requirement", target.id

        elif payload.action_type == CopilotApplyActionType.ADD_QUOTATION_LINE:
            if product is None or candidate is None or session.quotation_id != payload.target_quote_id:
                raise HTTPException(409, "Recommendation is not linked to the target quotation")
            target = await db.scalar(select(Quote).where(
                Quote.id == payload.target_quote_id,
                Quote.organization_id == organization_id,
            ).with_for_update())
            if target is None:
                raise HTTPException(409, "Linked quotation no longer exists")
            if target.status != QuoteStatus.DRAFT:
                raise HTTPException(409, "Only draft quotations can receive recommended lines")
            if _stale(target.updated_at, recommendation):
                raise HTTPException(409, "Quotation changed; regenerate recommendation")
            before_count = await db.scalar(select(func.count()).select_from(QuoteItem).where(
                QuoteItem.organization_id == organization_id, QuoteItem.quote_id == target.id
            ))
            before_total = str(target.grand_total)
            sort_order = await db.scalar(select(func.coalesce(func.max(QuoteItem.sort_order), -1)).where(
                QuoteItem.organization_id == organization_id, QuoteItem.quote_id == target.id
            ))
            item = QuoteItem(
                organization_id=organization_id,
                quote_id=target.id,
                product_id=product.id,
                sku_snapshot=product.sku,
                name_snapshot=product.name,
                description_snapshot=product.description,
                quantity=payload.quantity,
                unit=payload.unit or product.unit,
                currency=target.currency,
                sort_order=int(sort_order) + 1,
            )
            db.add(item)
            await db.flush()
            await calculate_quote(db, target)
            before = {"item_count": int(before_count or 0), "grand_total": before_total}
            after = {
                "item_count": int(before_count or 0) + 1,
                "quote_item_id": str(item.id),
                "grand_total": str(target.grand_total),
            }
            applied_fields = ["quote_items", "calculation_snapshot", "totals"]
            entity_type, entity_id = "quote", target.id

        else:
            if session.customer_id is None or recommendation.recommendation_type != "customer_requirement_metadata":
                raise HTTPException(409, "Recommendation is not linked to customer metadata")
            target = await db.scalar(select(Customer).where(
                Customer.id == session.customer_id,
                Customer.organization_id == organization_id,
            ).with_for_update())
            if target is None:
                raise HTTPException(409, "Linked customer no longer exists")
            if _stale(target.updated_at, recommendation):
                raise HTTPException(409, "Customer changed; regenerate recommendation")
            raw = recommendation.assumptions_json[0] if recommendation.assumptions_json else {}
            changes = CustomerUpdate.model_validate(raw.get("customer_metadata", {})).model_dump(
                mode="python", exclude_unset=True
            )
            allowed = {"notes", "shipping_address", "billing_address"}
            changes = {key: value for key, value in changes.items() if key in allowed}
            if not changes:
                raise HTTPException(409, "Recommendation has no supported customer metadata")
            before = {key: jsonable_encoder(getattr(target, key)) for key in changes}
            for key, value in changes.items():
                setattr(target, key, value)
            await db.flush()
            after = {key: jsonable_encoder(getattr(target, key)) for key in changes}
            applied_fields = sorted(changes)
            entity_type, entity_id = "customer", target.id

        now = datetime.now(UTC)
        action.status = CopilotActionStatus.EXECUTED
        action.target_resource_type = entity_type
        action.target_resource_id = entity_id
        action.executed_at = now
        action.result_payload_json = CopilotApplyResult(
            action_id=action.id,
            recommendation_id=recommendation.id,
            action_type=payload.action_type,
            status=action.status.value,
            updated_entity_type=entity_type,
            updated_entity_id=entity_id,
            applied_fields=applied_fields,
            before_values=before,
            after_values=after,
            applied_at=now,
            applied_by_user_id=user_id,
            warnings=warnings,
        ).model_dump(mode="json")
        recommendation.status = CopilotRecommendationStatus.APPLIED
        latency_ms = int((time.perf_counter() - started) * 1000)
        add_audit_log(db, organization_id, user_id, "copilot_apply_completed", "sales_copilot_action", action.id, {
            "session_id": str(session.id), "recommendation_id": str(recommendation.id),
            "action_id": str(action.id), "action_type": payload.action_type.value,
            "updated_entity_type": entity_type, "updated_entity_id": str(entity_id),
            "applied_fields": applied_fields, "latency_ms": latency_ms,
        })
        await db.commit()
        return _result(action)
    except HTTPException as error:
        await db.rollback()
        event = (
            "copilot_stale_recommendation_detected"
            if error.status_code == 409 and any(word in error.detail.casefold() for word in ("changed", "stale", "no longer"))
            else "copilot_apply_failed"
        )
        add_audit_log(db, organization_id, user_id, event, "sales_copilot_recommendation", recommendation_id, {
            "session_id": str(session_id), "recommendation_id": str(recommendation_id),
            "action_type": payload.action_type.value, "error_code": f"http_{error.status_code}",
            "latency_ms": int((time.perf_counter() - started) * 1000),
        })
        await db.commit()
        raise
    except Exception as error:
        await db.rollback()
        add_audit_log(db, organization_id, user_id, "copilot_apply_failed", "sales_copilot_recommendation", recommendation_id, {
            "session_id": str(session_id), "recommendation_id": str(recommendation_id),
            "action_type": payload.action_type.value, "error_type": type(error).__name__,
            "latency_ms": int((time.perf_counter() - started) * 1000),
        })
        await db.commit()
        raise
