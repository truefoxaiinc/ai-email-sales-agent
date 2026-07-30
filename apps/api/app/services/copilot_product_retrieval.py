import hashlib
import json
import re
import time
import uuid
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.product import Product
from app.models.sales_copilot import (
    CopilotRecommendationStatus,
    CopilotRunStatus,
    CopilotSessionStatus,
    SalesCopilotRecommendation,
    SalesCopilotRun,
)
from app.schemas.copilot_product_retrieval import (
    ProductCandidate,
    ProductRetrievalOptions,
    ProductRetrievalResult,
)
from app.schemas.copilot_requirement_analysis import (
    EvidenceSourceType,
    RequirementAnalysis,
    RequirementEvidence,
    RequirementStatus,
)
from app.services.audit import add_audit_log
from app.services.copilot_session_service import get_session

settings = get_settings()
TECHNICAL_FIELDS = {
    "compatibility", "capacity", "flow", "flow_rate", "pressure", "voltage", "power",
    "material", "dimensions", "certification", "environment", "operating_temperature",
}
COMPLIANCE_FIELDS = {"certification", "environment", "operating_temperature", "material"}
IDENTITY_FIELDS = {"product", "product_name", "category", "product_category", "requested_product"}


def scoring_weights() -> dict[str, int]:
    return {
        "technical": settings.copilot_product_weight_technical,
        "coverage": settings.copilot_product_weight_coverage,
        "compliance": settings.copilot_product_weight_compliance,
        "completeness": settings.copilot_product_weight_completeness,
        "confidence": settings.copilot_product_weight_confidence,
        "availability": settings.copilot_product_weight_availability,
        "missing_penalty": settings.copilot_product_missing_penalty,
    }


def _normalized(value: object) -> str:
    return " ".join(re.findall(r"[a-z0-9.]+", json.dumps(value, default=str).casefold()))


def _tokens(value: object) -> set[str]:
    return {token for token in _normalized(value).split() if len(token) > 1}


def _product_text(product: Product) -> str:
    return _normalized({
        "sku": product.sku,
        "name": product.name,
        "category": product.category,
        "description": product.description,
    })


def _product_excerpt(product: Product) -> str:
    return "; ".join(
        part for part in (
            f"SKU {product.sku}",
            f"name {product.name}",
            f"category {product.category}" if product.category else "",
            f"description {product.description}" if product.description else "",
            "availability active",
        ) if part
    )[:500]


def _matches(value: object, product_text: str) -> bool:
    normalized = _normalized(value)
    if normalized and normalized in product_text:
        return True
    tokens = _tokens(value)
    return bool(tokens) and len(tokens & set(product_text.split())) / len(tokens) >= 0.6


def _confidence_score(labels: list[str]) -> float:
    values = {"high": 100.0, "medium": 70.0, "low": 40.0}
    scores = [values.get(label, 0.0) for label in labels]
    return sum(scores) / len(scores) if scores else 0.0


def compare_product(product: Product, analysis: RequirementAnalysis, organization_id: uuid.UUID) -> ProductCandidate | None:
    fields = [
        field for field in analysis.requirements
        if field.value is not None
        and field.status in (RequirementStatus.CONFIRMED, RequirementStatus.AMBIGUOUS)
    ]
    product_text = _product_text(product)
    identity = [field for field in fields if field.field_name.casefold() in IDENTITY_FIELDS]
    if identity and not any(_matches(field.normalized_value or field.value, product_text) for field in identity):
        return None

    matching: list[str] = []
    unmatched: list[str] = []
    evidence: list[RequirementEvidence] = []
    for field in fields:
        if _matches(field.normalized_value or field.value, product_text):
            matching.append(field.field_name)
            evidence.extend(field.evidence)
        else:
            unmatched.append(field.field_name)

    technical = [field for field in fields if field.field_name.casefold() in TECHNICAL_FIELDS]
    compliance = [field for field in fields if field.field_name.casefold() in COMPLIANCE_FIELDS]
    tech_matches = sum(field.field_name in matching for field in technical)
    compliance_matches = sum(field.field_name in matching for field in compliance)
    technical_score = 100.0 * tech_matches / len(technical) if technical else 100.0
    coverage_score = 100.0 * len(matching) / len(fields) if fields else 0.0
    compliance_score = 100.0 * compliance_matches / len(compliance) if compliance else 100.0
    completeness_score = 25.0 * sum(bool(value) for value in (product.sku, product.name, product.category, product.description))
    confidence_score = _confidence_score([field.confidence_label.value for field in fields if field.field_name in matching])
    weights = scoring_weights()
    weighted = (
        technical_score * weights["technical"]
        + coverage_score * weights["coverage"]
        + compliance_score * weights["compliance"]
        + completeness_score * weights["completeness"]
        + confidence_score * weights["confidence"]
        + 100.0 * weights["availability"]
    ) / 100.0
    penalty = weights["missing_penalty"] * (len(unmatched) / len(fields) if fields else 1.0)
    overall = round(max(0.0, min(100.0, weighted - penalty)), 2)
    evidence.append(RequirementEvidence(
        source_type=EvidenceSourceType.STRUCTURED_PRODUCT,
        source_resource_id=product.id,
        source_title=product.name,
        supporting_excerpt=_product_excerpt(product),
        supports_field="product_candidate",
        organization_id=organization_id,
    ))
    warnings = [f"No catalog evidence supports requirement: {name}" for name in unmatched]
    return ProductCandidate(
        product_id=product.id,
        sku=product.sku,
        name=product.name,
        compatibility_summary=(
            f"Matches {len(matching)} of {len(fields)} evaluated requirements; "
            f"{len(unmatched)} require human review."
        ),
        matching_requirements=sorted(matching),
        unmatched_requirements=sorted(unmatched),
        missing_information=sorted(item.field_name for item in analysis.missing_information),
        technical_warnings=warnings,
        confidence="high" if overall >= 80 else "medium" if overall >= 55 else "low",
        evidence=evidence[:20],
        score_components={
            "technical": round(technical_score, 2),
            "coverage": round(coverage_score, 2),
            "compliance": round(compliance_score, 2),
            "completeness": round(completeness_score, 2),
            "confidence": round(confidence_score, 2),
            "availability": 100.0,
            "missing_penalty": round(penalty, 2),
        },
        overall_score=overall,
    )


def validate_candidate_evidence(candidate: ProductCandidate, product: Product, organization_id: uuid.UUID) -> bool:
    product_evidence = [
        item for item in candidate.evidence
        if item.source_type == EvidenceSourceType.STRUCTURED_PRODUCT
    ]
    return bool(
        product.organization_id == organization_id
        and product.is_active
        and product_evidence
        and all(
            item.organization_id == organization_id
            and item.source_resource_id == product.id
            and item.supports_field == "product_candidate"
            and _normalized(item.supporting_excerpt) == _normalized(_product_excerpt(product))
            for item in product_evidence
        )
        and all(item.organization_id == organization_id for item in candidate.evidence)
    )


def _blocking_reasons(analysis: RequirementAnalysis) -> list[str]:
    reasons = [
        f"Missing required product-search field: {item.field_name}"
        for item in analysis.missing_information if item.blocks_product_search
    ]
    reasons.extend(
        f"Unresolved conflict: {conflict.field_name}"
        for conflict in analysis.conflicts if conflict.requires_human_resolution
    )
    if not analysis.ready_for_product_search and not reasons:
        reasons.append("Requirement analysis is not ready for product search")
    return sorted(set(reasons))


async def retrieve_products(
    db: AsyncSession,
    organization_id: uuid.UUID,
    user_id: uuid.UUID,
    session_id: uuid.UUID,
    options: ProductRetrievalOptions,
) -> tuple[SalesCopilotRun, ProductRetrievalResult, list[SalesCopilotRecommendation]]:
    session = await get_session(db, organization_id, session_id)
    if session.status not in (CopilotSessionStatus.ACTIVE, CopilotSessionStatus.AWAITING_REVIEW):
        raise HTTPException(409, "Copilot session is not active")
    source_run = await db.scalar(select(SalesCopilotRun).where(
        SalesCopilotRun.organization_id == organization_id,
        SalesCopilotRun.session_id == session.id,
        SalesCopilotRun.run_type == "requirement_analysis",
        SalesCopilotRun.status.in_((CopilotRunStatus.COMPLETED, CopilotRunStatus.COMPLETED_WITH_WARNINGS)),
        SalesCopilotRun.validation_result_json["valid"].as_boolean().is_(True),
    ).order_by(SalesCopilotRun.created_at.desc()))
    if source_run is None:
        raise HTTPException(409, "A validated requirement analysis is required")
    analysis = RequirementAnalysis.model_validate(source_run.structured_output_json)
    weights = scoring_weights()
    fingerprint_payload = {
        "session_id": str(session.id),
        "source_run_id": str(source_run.id),
        "source_output": source_run.structured_output_json,
        "max_candidates": options.max_candidates,
        "idempotency_key": options.idempotency_key,
        "weights": weights,
    }
    fingerprint = hashlib.sha256(json.dumps(fingerprint_payload, sort_keys=True, default=str).encode()).hexdigest()
    existing = await db.scalar(select(SalesCopilotRun).where(
        SalesCopilotRun.organization_id == organization_id,
        SalesCopilotRun.session_id == session.id,
        SalesCopilotRun.run_type == "product_retrieval",
        SalesCopilotRun.request_fingerprint == fingerprint,
    ))
    if existing and not options.force_regenerate:
        recommendations = list((await db.scalars(select(SalesCopilotRecommendation).where(
            SalesCopilotRecommendation.organization_id == organization_id,
            SalesCopilotRecommendation.run_id == existing.id,
            SalesCopilotRecommendation.recommendation_type == "product_candidate",
        ))).all())
        return existing, ProductRetrievalResult.model_validate(existing.structured_output_json), recommendations
    if options.force_regenerate:
        fingerprint = hashlib.sha256(f"{fingerprint}:{uuid.uuid4()}".encode()).hexdigest()

    started = time.perf_counter()
    run = SalesCopilotRun(
        organization_id=organization_id,
        session_id=session.id,
        run_type="product_retrieval",
        request_fingerprint=fingerprint,
        status=CopilotRunStatus.RUNNING,
        requested_by_user_id=user_id,
        model="deterministic-product-retrieval",
        prompt_version="phase7-product-retrieval-v1",
        input_summary_json={"source_requirement_run_id": str(source_run.id)},
        structured_output_json={},
        validation_result_json={},
        evidence_json=[],
        token_usage_json={},
    )
    db.add(run)
    try:
        await db.flush()
    except IntegrityError as error:
        await db.rollback()
        raise HTTPException(409, "An identical product retrieval already exists") from error
    add_audit_log(db, organization_id, user_id, "copilot_product_retrieval_started", "sales_copilot_run", run.id, {
        "session_id": str(session.id), "run_id": str(run.id), "source_requirement_run_id": str(source_run.id),
    })
    try:
        blocking = _blocking_reasons(analysis)
        candidates: list[ProductCandidate] = []
        if not blocking:
            products = list((await db.scalars(select(Product).where(
                Product.organization_id == organization_id,
                Product.is_active.is_(True),
            ).order_by(Product.sku.asc(), Product.id.asc()))).all())
            for product in products:
                candidate = compare_product(product, analysis, organization_id)
                if candidate and validate_candidate_evidence(candidate, product, organization_id):
                    candidates.append(candidate)
            candidates.sort(key=lambda item: (-item.overall_score, item.sku.casefold(), str(item.product_id)))
            candidates = candidates[:options.max_candidates]
        result = ProductRetrievalResult(
            candidates=candidates,
            blocked=bool(blocking),
            blocking_reasons=blocking,
            source_requirement_run_id=source_run.id,
            scoring_weights=weights,
        )
        recommendations: list[SalesCopilotRecommendation] = []
        for candidate in candidates:
            recommendation = SalesCopilotRecommendation(
                organization_id=organization_id,
                session_id=session.id,
                run_id=run.id,
                recommendation_type="product_candidate",
                status=CopilotRecommendationStatus.PENDING_REVIEW,
                title=f"Review product candidate {candidate.sku}",
                summary=candidate.compatibility_summary,
                rationale="Deterministic catalog comparison; no product has been applied.",
                confidence_label=candidate.confidence,
                assumptions_json=[candidate.model_dump(mode="json")],
                warnings_json=candidate.technical_warnings,
                missing_information_json=candidate.missing_information,
                evidence_json=[item.model_dump(mode="json") for item in candidate.evidence],
            )
            db.add(recommendation)
            await db.flush()
            recommendations.append(recommendation)
            add_audit_log(db, organization_id, user_id, "copilot_product_recommendation_created", "sales_copilot_recommendation", recommendation.id, {
                "session_id": str(session.id), "run_id": str(run.id), "product_id": str(candidate.product_id),
                "score": candidate.overall_score, "status": recommendation.status.value,
            })
        run.status = CopilotRunStatus.COMPLETED
        run.structured_output_json = result.model_dump(mode="json")
        run.validation_result_json = {"valid": True, "candidate_count": len(candidates), "blocked": bool(blocking)}
        run.evidence_json = [
            item.model_dump(mode="json") for candidate in candidates for item in candidate.evidence
        ]
        run.latency_ms = int((time.perf_counter() - started) * 1000)
        run.completed_at = datetime.now(timezone.utc)
        add_audit_log(db, organization_id, user_id, "copilot_product_retrieval_completed", "sales_copilot_run", run.id, {
            "session_id": str(session.id), "run_id": str(run.id), "status": run.status.value,
            "candidate_count": len(candidates), "blocked": bool(blocking), "latency_ms": run.latency_ms,
        })
        await db.commit()
        await db.refresh(run)
        return run, result, recommendations
    except Exception as error:
        run.status = CopilotRunStatus.FAILED
        run.error_code = "product_retrieval_failed"
        run.error_message_safe = "Product retrieval could not be completed"
        run.completed_at = datetime.now(timezone.utc)
        add_audit_log(db, organization_id, user_id, "copilot_product_retrieval_failed", "sales_copilot_run", run.id, {
            "session_id": str(session.id), "run_id": str(run.id), "error_type": type(error).__name__,
        })
        await db.commit()
        raise
