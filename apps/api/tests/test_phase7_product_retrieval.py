import asyncio
import uuid
from datetime import UTC, datetime

import pytest
from fastapi import HTTPException

from app.core.middleware import RATE_RULES
from app.models.product import Product
from app.models.sales_copilot import (
    CopilotRunStatus,
    CopilotSessionStatus,
    SalesCopilotRun,
    SalesCopilotSession,
)
from app.schemas.copilot_product_retrieval import ProductRetrievalOptions
from app.schemas.copilot_requirement_analysis import (
    AnalyzedRequirementField,
    ConfidenceLabel,
    MissingImportance,
    MissingInformationItem,
    RequirementAnalysis,
    RequirementConflict,
    RequirementEvidence,
    RequirementStatus,
)
from app.services.copilot_product_retrieval import (
    compare_product,
    retrieve_products,
    scoring_weights,
    validate_candidate_evidence,
)
from conftest import TestSession


def evidence(org_id: uuid.UUID, field_name: str) -> RequirementEvidence:
    return RequirementEvidence(
        source_type="user_input",
        source_resource_id=uuid.uuid4(),
        source_title="Validated requirement analysis",
        supporting_excerpt=f"Confirmed {field_name}",
        supports_field=field_name,
        organization_id=org_id,
    )


def requirement_field(org_id: uuid.UUID, name: str, value: object) -> AnalyzedRequirementField:
    return AnalyzedRequirementField(
        field_name=name,
        value=value,
        normalized_value=value,
        status=RequirementStatus.CONFIRMED,
        confidence_label=ConfidenceLabel.HIGH,
        requires_human_confirmation=False,
        source_type="user_input",
        source_resource_id=uuid.uuid4(),
        evidence=[evidence(org_id, name)],
        warnings=[],
    )


def analysis(org_id: uuid.UUID, *, blocked: bool = False, conflict: bool = False) -> RequirementAnalysis:
    fields = [
        requirement_field(org_id, "product_name", "industrial pump"),
        requirement_field(org_id, "flow_rate", "150 L/min"),
        requirement_field(org_id, "voltage", "230 V"),
        requirement_field(org_id, "certification", "CE"),
    ]
    missing = [MissingInformationItem(
        field_name="operating_temperature",
        importance=MissingImportance.REQUIRED,
        reason="Required for safe selection",
        suggested_customer_question="What operating temperature is required?",
        blocks_product_search=True,
        blocks_quotation=True,
        related_evidence=[],
    )] if blocked else []
    conflicts = [RequirementConflict(
        field_name="voltage",
        value_a="230 V",
        source_a=evidence(org_id, "voltage"),
        value_b="415 V",
        source_b=evidence(org_id, "voltage"),
        explanation="Two supported voltage values conflict.",
    )] if conflict else []
    return RequirementAnalysis(
        summary="Validated pump requirements.",
        customer_objective=requirement_field(org_id, "customer_objective", "select pump"),
        requirements=fields,
        missing_information=missing,
        conflicts=conflicts,
        assumptions=[],
        warnings=[],
        ready_for_product_search=not blocked and not conflict,
        ready_for_quotation=False,
    )


async def seed(org_id: uuid.UUID, user_id: uuid.UUID, value: RequirementAnalysis):
    session_id, run_id = uuid.uuid4(), uuid.uuid4()
    async with TestSession() as db:
        db.add(SalesCopilotSession(
            id=session_id,
            organization_id=org_id,
            created_by_user_id=user_id,
            status=CopilotSessionStatus.ACTIVE,
            title="Product retrieval",
            model="advisory",
            prompt_version="phase7-v1",
            context_snapshot_json={},
        ))
        db.add(SalesCopilotRun(
            id=run_id,
            organization_id=org_id,
            session_id=session_id,
            run_type="requirement_analysis",
            request_fingerprint=uuid.uuid4().hex,
            status=CopilotRunStatus.COMPLETED,
            requested_by_user_id=user_id,
            model="mock",
            prompt_version="test",
            input_summary_json={},
            structured_output_json=value.model_dump(mode="json"),
            validation_result_json={"valid": True, "citation_failures": 0},
            evidence_json=[],
            token_usage_json={},
            completed_at=datetime.now(UTC),
        ))
        await db.commit()
    return session_id


def test_successful_retrieval_is_scored_ordered_grounded_and_idempotent(client, admin_session):
    async def scenario():
        org_id = uuid.UUID(admin_session["body"]["user"]["organization_id"])
        user_id = uuid.UUID(admin_session["body"]["user"]["id"])
        session_id = await seed(org_id, user_id, analysis(org_id))
        async with TestSession() as db:
            db.add_all([
                Product(
                    organization_id=org_id, sku="P-200", name="Industrial Pump Pro",
                    category="Industrial pump", description="150 L/min 230 V CE",
                    is_active=True,
                ),
                Product(
                    organization_id=org_id, sku="P-100", name="Industrial Pump Basic",
                    category="Industrial pump", description="150 L/min",
                    is_active=True,
                ),
                Product(
                    organization_id=org_id, sku="P-000", name="Industrial Pump Retired",
                    category="Industrial pump", description="150 L/min 230 V CE",
                    is_active=False,
                ),
                Product(
                    organization_id=uuid.uuid4(), sku="FOREIGN", name="Industrial Pump Foreign",
                    category="Industrial pump", description="150 L/min 230 V CE",
                    is_active=True,
                ),
            ])
            await db.commit()
            options = ProductRetrievalOptions(idempotency_key="stable-request")
            run, result, recommendations = await retrieve_products(db, org_id, user_id, session_id, options)
            repeated, repeated_result, repeated_recommendations = await retrieve_products(
                db, org_id, user_id, session_id, options
            )
            assert run.status == CopilotRunStatus.COMPLETED
            assert [item.sku for item in result.candidates] == ["P-200", "P-100"]
            assert result.candidates[0].overall_score > result.candidates[1].overall_score
            assert all(item.human_confirmation_required for item in result.candidates)
            assert all(item.evidence for item in result.candidates)
            assert len(recommendations) == 2
            assert all(item.recommendation_type == "product_candidate" for item in recommendations)
            assert all(item.status.value == "pending_review" for item in recommendations)
            assert repeated.id == run.id
            assert repeated_result == result
            assert {item.id for item in repeated_recommendations} == {item.id for item in recommendations}

    asyncio.run(scenario())


@pytest.mark.parametrize("blocked, conflict, expected", [
    (True, False, "Missing required product-search field"),
    (False, True, "Unresolved conflict"),
])
def test_blocking_information_returns_structured_explanation(client, admin_session, blocked, conflict, expected):
    async def scenario():
        org_id = uuid.UUID(admin_session["body"]["user"]["organization_id"])
        user_id = uuid.UUID(admin_session["body"]["user"]["id"])
        session_id = await seed(org_id, user_id, analysis(org_id, blocked=blocked, conflict=conflict))
        async with TestSession() as db:
            db.add(Product(
                organization_id=org_id, sku="P-1", name="Industrial Pump",
                category="Industrial pump", description="150 L/min 230 V CE", is_active=True,
            ))
            await db.commit()
            _, result, recommendations = await retrieve_products(
                db, org_id, user_id, session_id, ProductRetrievalOptions()
            )
            assert result.blocked
            assert not result.candidates
            assert expected in result.blocking_reasons[0]
            assert not recommendations

    asyncio.run(scenario())


def test_no_match_tie_breaking_weights_and_unsupported_specs_are_deterministic(client, admin_session):
    org_id = uuid.UUID(admin_session["body"]["user"]["organization_id"])
    value = analysis(org_id)
    unrelated = Product(
        id=uuid.uuid4(), organization_id=org_id, sku="X", name="Safety Gloves",
        category="Safety", description="CE", is_active=True,
    )
    assert compare_product(unrelated, value, org_id) is None
    first = Product(
        id=uuid.uuid4(), organization_id=org_id, sku="A-1", name="Industrial Pump",
        category="Industrial pump", description="150 L/min", is_active=True,
    )
    second = Product(
        id=uuid.uuid4(), organization_id=org_id, sku="B-1", name="Industrial Pump",
        category="Industrial pump", description="150 L/min", is_active=True,
    )
    candidates = [compare_product(second, value, org_id), compare_product(first, value, org_id)]
    candidates.sort(key=lambda item: (-item.overall_score, item.sku, str(item.product_id)))
    assert [item.sku for item in candidates] == ["A-1", "B-1"]
    assert candidates[0].overall_score == candidates[1].overall_score
    assert "voltage" in candidates[0].unmatched_requirements
    assert "certification" in candidates[0].unmatched_requirements
    assert sum(value for key, value in scoring_weights().items() if key != "missing_penalty") == 100


def test_evidence_validation_rejects_tampering_and_cross_tenant_product(client, admin_session):
    org_id = uuid.UUID(admin_session["body"]["user"]["organization_id"])
    product = Product(
        id=uuid.uuid4(), organization_id=org_id, sku="P-1", name="Industrial Pump",
        category="Industrial pump", description="150 L/min 230 V CE", is_active=True,
    )
    candidate = compare_product(product, analysis(org_id), org_id)
    assert candidate and validate_candidate_evidence(candidate, product, org_id)
    tampered = candidate.model_copy(deep=True)
    tampered.evidence[-1].supporting_excerpt = "Invented 500 bar certification"
    assert not validate_candidate_evidence(tampered, product, org_id)
    product.organization_id = uuid.uuid4()
    assert not validate_candidate_evidence(candidate, product, org_id)


def test_invalid_session_cross_tenant_api_and_rate_limit_rule(client, admin_session):
    foreign_org, foreign_user = uuid.uuid4(), uuid.uuid4()
    session_id = asyncio.run(seed(foreign_org, foreign_user, analysis(foreign_org)))
    response = client.post(
        f"/api/v1/copilot/sessions/{session_id}/retrieve-products",
        headers=admin_session["headers"],
        json={},
    )
    assert response.status_code == 404
    response = client.get(
        f"/api/v1/copilot/runs/{uuid.uuid4()}/product-candidates",
        headers=admin_session["headers"],
    )
    assert response.status_code == 404
    assert any(
        "POST" in rule.methods
        and rule.pattern.match("/api/v1/copilot/sessions/abc/retrieve-products")
        for rule in RATE_RULES
    )


def test_retrieval_requires_validated_requirement_analysis(client, admin_session):
    async def scenario():
        org_id = uuid.UUID(admin_session["body"]["user"]["organization_id"])
        user_id = uuid.UUID(admin_session["body"]["user"]["id"])
        session_id = uuid.uuid4()
        async with TestSession() as db:
            db.add(SalesCopilotSession(
                id=session_id, organization_id=org_id, created_by_user_id=user_id,
                status=CopilotSessionStatus.ACTIVE, title="No analysis",
                model="advisory", prompt_version="phase7-v1", context_snapshot_json={},
            ))
            await db.commit()
            with pytest.raises(HTTPException) as error:
                await retrieve_products(db, org_id, user_id, session_id, ProductRetrievalOptions())
            assert error.value.status_code == 409

    asyncio.run(scenario())
