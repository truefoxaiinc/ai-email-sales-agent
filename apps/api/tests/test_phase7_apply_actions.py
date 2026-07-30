import asyncio
import inspect
import uuid
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi import HTTPException
from sqlalchemy import select

from app.core.middleware import RATE_RULES
from app.models.email import AuditLog
from app.models.customer import Customer
from app.models.product import Product, ProductPrice
from app.models.quote import Quote, QuoteItem, QuoteStatus
from app.models.sales import (
    QuotationReadiness,
    SalesEnquiryType,
    SalesRequirement,
    SalesRequirementStatus,
)
from app.models.sales_copilot import (
    CopilotRecommendationStatus,
    CopilotRunStatus,
    SalesCopilotAction,
    SalesCopilotRecommendation,
    SalesCopilotRun,
    SalesCopilotSession,
    CopilotSessionStatus,
)
from app.schemas.copilot_apply_actions import CopilotApplyRequest
from app.schemas.copilot_product_retrieval import ProductCandidate
from app.schemas.copilot_requirement_analysis import RequirementEvidence
from app.schemas.copilot_requirement_analysis import (
    AnalyzedRequirementField,
    ConfidenceLabel,
    RequirementAnalysis,
    RequirementStatus,
)
from app.services.copilot_apply_actions import apply_recommendation
from conftest import TestSession


async def seed_product_recommendation(
    org_id: uuid.UUID,
    user_id: uuid.UUID,
    *,
    status: CopilotRecommendationStatus = CopilotRecommendationStatus.ACCEPTED,
):
    requirement_id, session_id, run_id, recommendation_id, product_id = (
        uuid.uuid4() for _ in range(5)
    )
    async with TestSession() as db:
        requirement = SalesRequirement(
            id=requirement_id,
            organization_id=org_id,
            email_thread_id=uuid.uuid4(),
            email_message_id=uuid.uuid4(),
            ai_analysis_id=uuid.uuid4(),
            enquiry_type=SalesEnquiryType.QUOTATION_REQUEST,
            requested_items=[{"product_name": "Original item", "quantity": 1}],
            service_requirements=[],
            special_conditions=[],
            missing_fields=[],
            ambiguities=[],
            quotation_readiness=QuotationReadiness.READY_FOR_PRODUCT_MATCHING,
            confidence=0.9,
            extraction_version="test",
            status=SalesRequirementStatus.REVIEWED,
        )
        product = Product(
            id=product_id,
            organization_id=org_id,
            sku="APPLY-PUMP",
            name="Industrial Pump",
            category="Industrial pump",
            description="150 L/min 230 V CE",
            unit="each",
            is_active=True,
        )
        session = SalesCopilotSession(
            id=session_id,
            organization_id=org_id,
            created_by_user_id=user_id,
            sales_requirement_id=requirement_id,
            status=CopilotSessionStatus.ACTIVE,
            title="Apply acceptance",
            model="advisory",
            prompt_version="phase7-v1",
            context_snapshot_json={},
        )
        db.add_all([requirement, product, session])
        await db.flush()
        run = SalesCopilotRun(
            id=run_id,
            organization_id=org_id,
            session_id=session_id,
            run_type="product_retrieval",
            request_fingerprint=uuid.uuid4().hex,
            status=CopilotRunStatus.COMPLETED,
            requested_by_user_id=user_id,
            model="deterministic",
            prompt_version="test",
            input_summary_json={},
            structured_output_json={},
            validation_result_json={"valid": True},
            evidence_json=[],
            token_usage_json={},
        )
        evidence = RequirementEvidence(
            source_type="structured_product",
            source_resource_id=product_id,
            source_title=product.name,
            supporting_excerpt=(
                "SKU APPLY-PUMP; name Industrial Pump; category Industrial pump; "
                "description 150 L/min 230 V CE; availability active"
            ),
            supports_field="product_candidate",
            organization_id=org_id,
        )
        candidate = ProductCandidate(
            product_id=product_id,
            sku=product.sku,
            name=product.name,
            compatibility_summary="Matches validated pump requirements.",
            matching_requirements=["product_name", "flow_rate"],
            unmatched_requirements=[],
            missing_information=[],
            technical_warnings=[],
            confidence="high",
            evidence=[evidence],
            score_components={"technical": 100},
            overall_score=100,
        )
        recommendation = SalesCopilotRecommendation(
            id=recommendation_id,
            organization_id=org_id,
            session_id=session_id,
            run_id=run_id,
            recommendation_type="product_candidate",
            status=status,
            title="Apply pump",
            summary="Grounded candidate",
            rationale="Deterministic comparison",
            confidence_label="high",
            assumptions_json=[candidate.model_dump(mode="json")],
            warnings_json=[],
            missing_information_json=[],
            evidence_json=[evidence.model_dump(mode="json")],
            reviewed_by_user_id=user_id if status == CopilotRecommendationStatus.ACCEPTED else None,
            reviewed_at=datetime.now(UTC) if status == CopilotRecommendationStatus.ACCEPTED else None,
        )
        db.add_all([run, recommendation])
        await db.commit()
    return requirement_id, session_id, recommendation_id, product_id


def apply_payload(key: str = "apply-stable-key") -> CopilotApplyRequest:
    return CopilotApplyRequest(
        confirmed=True,
        idempotency_key=key,
        action_type="apply_selected_product",
        quantity=2,
    )


def test_successful_apply_is_atomic_audited_and_idempotent(client, admin_session):
    async def scenario():
        org_id = uuid.UUID(admin_session["body"]["user"]["organization_id"])
        user_id = uuid.UUID(admin_session["body"]["user"]["id"])
        requirement_id, _, recommendation_id, _ = await seed_product_recommendation(
            org_id, user_id
        )
        async with TestSession() as db:
            result = await apply_recommendation(
                db, org_id, user_id, recommendation_id, apply_payload()
            )
            duplicate = await apply_recommendation(
                db, org_id, user_id, recommendation_id, apply_payload()
            )
            requirement = await db.get(SalesRequirement, requirement_id)
            recommendation = await db.get(SalesCopilotRecommendation, recommendation_id)
            actions = list((await db.scalars(select(SalesCopilotAction))).all())
            events = list((await db.scalars(select(AuditLog.action))).all())
            assert result.action_id == duplicate.action_id
            assert len(actions) == 1
            assert actions[0].status.value == "executed"
            assert requirement.requested_items[-1]["sku"] == "APPLY-PUMP"
            assert requirement.requested_items[-1]["quantity"] == "2"
            assert recommendation.status == CopilotRecommendationStatus.APPLIED
            assert result.before_values != result.after_values
            assert "copilot_apply_started" in events
            assert "copilot_apply_completed" in events
            assert "copilot_duplicate_apply_prevented" in events

    asyncio.run(scenario())


def test_apply_api_requires_confirmation_and_supports_safe_action_read(client, admin_session):
    org_id = uuid.UUID(admin_session["body"]["user"]["organization_id"])
    user_id = uuid.UUID(admin_session["body"]["user"]["id"])
    _, _, recommendation_id, _ = asyncio.run(seed_product_recommendation(org_id, user_id))
    rejected = client.post(
        f"/api/v1/copilot/recommendations/{recommendation_id}/apply",
        headers=admin_session["headers"],
        json={
            "confirmed": False,
            "idempotency_key": "explicit-confirm",
            "action_type": "apply_selected_product",
            "quantity": 2,
        },
    )
    assert rejected.status_code == 422
    applied = client.post(
        f"/api/v1/copilot/recommendations/{recommendation_id}/apply",
        headers=admin_session["headers"],
        json={
            "confirmed": True,
            "idempotency_key": "explicit-confirm",
            "action_type": "apply_selected_product",
            "quantity": 2,
        },
    )
    assert applied.status_code == 200
    read = client.get(
        f"/api/v1/copilot/actions/{applied.json()['action_id']}",
        headers=admin_session["headers"],
    )
    assert read.status_code == 200
    assert read.json() == applied.json()


def test_workspace_is_tenant_scoped_and_returns_only_sanitized_audit(client, admin_session):
    org_id = uuid.UUID(admin_session["body"]["user"]["organization_id"])
    user_id = uuid.UUID(admin_session["body"]["user"]["id"])
    _, session_id, recommendation_id, _ = asyncio.run(
        seed_product_recommendation(org_id, user_id)
    )

    applied = client.post(
        f"/api/v1/copilot/recommendations/{recommendation_id}/apply",
        headers=admin_session["headers"],
        json={
            "confirmed": True,
            "idempotency_key": "workspace-review",
            "action_type": "apply_selected_product",
            "quantity": 2,
        },
    )
    assert applied.status_code == 200

    response = client.get(
        f"/api/v1/copilot/sessions/{session_id}/workspace",
        headers=admin_session["headers"],
    )
    assert response.status_code == 200
    body = response.json()
    assert body["session"]["id"] == str(session_id)
    assert len(body["runs"]) == 1
    assert len(body["recommendations"]) == 1
    assert len(body["actions"]) == 1
    assert body["actions"][0]["result"]["action_id"] == applied.json()["action_id"]
    assert body["audit_timeline"]
    assert all(set(event) == {"event", "created_at"} for event in body["audit_timeline"])
    serialized = response.text.lower()
    assert "idempotency_key" not in serialized
    assert "secret" not in serialized

    foreign_session_id = asyncio.run(
        seed_product_recommendation(uuid.uuid4(), uuid.uuid4())
    )[1]
    foreign = client.get(
        f"/api/v1/copilot/sessions/{foreign_session_id}/workspace",
        headers=admin_session["headers"],
    )
    assert foreign.status_code == 404
    assert foreign.json()["error"]["message"] == "Copilot session not found"


def test_stale_product_recommendation_is_rejected_without_mutation(client, admin_session):
    async def scenario():
        org_id = uuid.UUID(admin_session["body"]["user"]["organization_id"])
        user_id = uuid.UUID(admin_session["body"]["user"]["id"])
        requirement_id, _, recommendation_id, product_id = await seed_product_recommendation(
            org_id, user_id
        )
        async with TestSession() as db:
            product = await db.get(Product, product_id)
            product.updated_at = datetime.now(UTC) + timedelta(minutes=1)
            await db.commit()
            with pytest.raises(HTTPException) as error:
                await apply_recommendation(
                    db, org_id, user_id, recommendation_id, apply_payload("stale-key")
                )
            requirement = await db.get(SalesRequirement, requirement_id)
            recommendation = await db.get(SalesCopilotRecommendation, recommendation_id)
            assert error.value.status_code == 409
            assert requirement.requested_items == [{"product_name": "Original item", "quantity": 1}]
            assert recommendation.status == CopilotRecommendationStatus.ACCEPTED
            assert await db.scalar(select(AuditLog).where(
                AuditLog.action == "copilot_stale_recommendation_detected"
            ))

    asyncio.run(scenario())


def test_invalid_status_missing_and_cross_tenant_are_safe(client, admin_session):
    org_id = uuid.UUID(admin_session["body"]["user"]["organization_id"])
    user_id = uuid.UUID(admin_session["body"]["user"]["id"])
    _, _, pending_id, _ = asyncio.run(seed_product_recommendation(
        org_id, user_id, status=CopilotRecommendationStatus.PENDING_REVIEW
    ))
    invalid = client.post(
        f"/api/v1/copilot/recommendations/{pending_id}/apply",
        headers=admin_session["headers"],
        json={
            "confirmed": True,
            "idempotency_key": "pending-status",
            "action_type": "apply_selected_product",
            "quantity": 1,
        },
    )
    assert invalid.status_code == 409
    missing = client.post(
        f"/api/v1/copilot/recommendations/{uuid.uuid4()}/apply",
        headers=admin_session["headers"],
        json={
            "confirmed": True,
            "idempotency_key": "missing-recommendation",
            "action_type": "apply_selected_product",
            "quantity": 1,
        },
    )
    assert missing.status_code == 404
    foreign_id = asyncio.run(seed_product_recommendation(
        uuid.uuid4(), uuid.uuid4()
    ))[2]
    foreign = client.post(
        f"/api/v1/copilot/recommendations/{foreign_id}/apply",
        headers=admin_session["headers"],
        json={
            "confirmed": True,
            "idempotency_key": "foreign-recommendation",
            "action_type": "apply_selected_product",
            "quantity": 1,
        },
    )
    assert foreign.status_code == 404
    assert foreign.json()["error"]["message"] == "Copilot recommendation not found"


def test_failed_action_rolls_back_and_records_safe_failure(client, admin_session):
    async def scenario():
        org_id = uuid.UUID(admin_session["body"]["user"]["organization_id"])
        user_id = uuid.UUID(admin_session["body"]["user"]["id"])
        requirement_id, _, recommendation_id, _ = await seed_product_recommendation(
            org_id, user_id
        )
        async with TestSession() as db:
            recommendation = await db.get(SalesCopilotRecommendation, recommendation_id)
            recommendation.recommendation_type = "requirement_update"
            recommendation.evidence_json = []
            await db.commit()
            with pytest.raises(HTTPException) as error:
                await apply_recommendation(
                    db,
                    org_id,
                    user_id,
                    recommendation_id,
                    CopilotApplyRequest(
                        confirmed=True,
                        idempotency_key="unsupported-action",
                        action_type="update_sales_requirement",
                    ),
                )
            requirement = await db.get(SalesRequirement, requirement_id)
            assert error.value.status_code == 409
            assert requirement.requested_items == [{"product_name": "Original item", "quantity": 1}]
            assert not await db.scalar(select(SalesCopilotAction))
            failure = await db.scalar(select(AuditLog).where(
                AuditLog.action == "copilot_apply_failed"
            ))
            assert failure
            assert "prompt" not in str(failure.metadata_json).casefold()

    asyncio.run(scenario())


def test_service_uses_record_locks_and_database_idempotency_constraint():
    source = inspect.getsource(apply_recommendation)
    assert source.count(".with_for_update()") >= 5
    assert "idempotency_key" in source
    assert "IntegrityError" in source
    assert any(
        "POST" in rule.methods
        and rule.pattern.match("/api/v1/copilot/recommendations/abc/apply")
        for rule in RATE_RULES
    )


def test_requirement_field_and_customer_metadata_actions_apply_only_proposal(client, admin_session):
    async def scenario():
        org_id = uuid.UUID(admin_session["body"]["user"]["organization_id"])
        user_id = uuid.UUID(admin_session["body"]["user"]["id"])
        requirement_id, session_id, recommendation_id, _ = await seed_product_recommendation(
            org_id, user_id
        )
        async with TestSession() as db:
            recommendation = await db.get(SalesCopilotRecommendation, recommendation_id)
            run = await db.get(SalesCopilotRun, recommendation.run_id)
            requirement = await db.get(SalesRequirement, requirement_id)
            requirement.updated_at = recommendation.created_at - timedelta(seconds=1)
            proposal_evidence = RequirementEvidence(
                source_type="sales_requirement",
                source_resource_id=requirement.id,
                source_title="Structured requirement",
                supporting_excerpt="Original item",
                supports_field="delivery_location",
                organization_id=org_id,
            )
            proposed_field = AnalyzedRequirementField(
                field_name="delivery_location",
                value="Kochi",
                normalized_value="Kochi",
                status=RequirementStatus.AMBIGUOUS,
                confidence_label=ConfidenceLabel.MEDIUM,
                requires_human_confirmation=True,
                source_type="sales_requirement",
                source_resource_id=requirement.id,
                evidence=[proposal_evidence],
                warnings=[],
            )
            objective = AnalyzedRequirementField(
                field_name="customer_objective",
                value=None,
                normalized_value=None,
                status=RequirementStatus.UNSUPPORTED,
                confidence_label=ConfidenceLabel.INSUFFICIENT_EVIDENCE,
                requires_human_confirmation=True,
                evidence=[],
                warnings=[],
            )
            analysis = RequirementAnalysis(
                summary="Delivery requires confirmation",
                customer_objective=objective,
                requirements=[proposed_field],
                missing_information=[],
                conflicts=[],
                assumptions=[],
                warnings=[],
                ready_for_product_search=True,
                ready_for_quotation=False,
            )
            run.structured_output_json = analysis.model_dump(mode="json")
            recommendation.recommendation_type = "requirement_update"
            recommendation.evidence_json = [proposal_evidence.model_dump(mode="json")]
            await db.commit()
            result = await apply_recommendation(
                db,
                org_id,
                user_id,
                recommendation_id,
                CopilotApplyRequest(
                    confirmed=True,
                    idempotency_key="requirement-update",
                    action_type="update_sales_requirement",
                ),
            )
            requirement = await db.get(SalesRequirement, requirement_id)
            assert requirement.delivery_location == "Kochi"
            assert result.applied_fields == ["delivery_location"]

        customer_id = uuid.uuid4()
        async with TestSession() as db:
            customer = Customer(
                id=customer_id,
                organization_id=org_id,
                company_name="Apply Customer",
                customer_code="APPLY-CUSTOMER",
                notes="Original",
                is_active=True,
            )
            db.add(customer)
            await db.flush()
            session = SalesCopilotSession(
                organization_id=org_id,
                created_by_user_id=user_id,
                customer_id=customer_id,
                status=CopilotSessionStatus.ACTIVE,
                title="Customer metadata apply",
                model="advisory",
                prompt_version="phase7-v1",
                context_snapshot_json={},
            )
            db.add(session)
            await db.flush()
            run = SalesCopilotRun(
                organization_id=org_id,
                session_id=session.id,
                run_type="customer_metadata",
                request_fingerprint=uuid.uuid4().hex,
                status=CopilotRunStatus.COMPLETED,
                requested_by_user_id=user_id,
                model="deterministic",
                prompt_version="test",
                input_summary_json={},
                structured_output_json={},
                validation_result_json={"valid": True},
                evidence_json=[],
                token_usage_json={},
            )
            db.add(run)
            await db.flush()
            recommendation = SalesCopilotRecommendation(
                organization_id=org_id,
                session_id=session.id,
                run_id=run.id,
                recommendation_type="customer_requirement_metadata",
                status=CopilotRecommendationStatus.ACCEPTED,
                title="Customer note",
                summary="Add confirmed requirement note",
                rationale="Human-reviewed metadata",
                confidence_label="high",
                assumptions_json=[{"customer_metadata": {"notes": "Requires marine-grade equipment"}}],
                warnings_json=[],
                missing_information_json=[],
                evidence_json=[],
                reviewed_by_user_id=user_id,
                reviewed_at=datetime.now(UTC),
            )
            db.add(recommendation)
            await db.commit()
            customer.updated_at = recommendation.created_at - timedelta(seconds=1)
            await db.commit()
            result = await apply_recommendation(
                db,
                org_id,
                user_id,
                recommendation.id,
                CopilotApplyRequest(
                    confirmed=True,
                    idempotency_key="customer-metadata",
                    action_type="update_customer_requirement_metadata",
                ),
            )
            customer = await db.get(Customer, customer_id)
            assert customer.notes == "Requires marine-grade equipment"
            assert result.updated_entity_type == "customer"

    asyncio.run(scenario())


def test_quotation_line_uses_existing_deterministic_pricing(client, admin_session):
    async def scenario():
        org_id = uuid.UUID(admin_session["body"]["user"]["organization_id"])
        user_id = uuid.UUID(admin_session["body"]["user"]["id"])
        requirement_id, session_id, recommendation_id, product_id = await seed_product_recommendation(
            org_id, user_id
        )
        quote_id = uuid.uuid4()
        async with TestSession() as db:
            recommendation = await db.get(SalesCopilotRecommendation, recommendation_id)
            session = await db.get(SalesCopilotSession, session_id)
            quote = Quote(
                id=quote_id,
                organization_id=org_id,
                sales_requirement_id=requirement_id,
                email_thread_id=uuid.uuid4(),
                quote_number="Q-APPLY-001",
                version_number=1,
                status=QuoteStatus.DRAFT,
                currency="USD",
                issue_date=date.today(),
                valid_until=date.today() + timedelta(days=30),
                subtotal=0,
                item_discount_total=0,
                order_discount_total=0,
                delivery_total=0,
                tax_total=0,
                grand_total=0,
                tax_rate=0,
                delivery_method="no_delivery",
                calculation_snapshot={},
                created_by_user_id=user_id,
            )
            price = ProductPrice(
                organization_id=org_id,
                product_id=product_id,
                currency="USD",
                unit_price=Decimal("125.00"),
                minimum_quantity=1,
                effective_from=date.today(),
                is_active=True,
            )
            db.add_all([quote, price])
            await db.flush()
            session.quotation_id = quote.id
            quote.updated_at = recommendation.created_at - timedelta(seconds=1)
            await db.commit()
            result = await apply_recommendation(
                db,
                org_id,
                user_id,
                recommendation_id,
                CopilotApplyRequest(
                    confirmed=True,
                    idempotency_key="quotation-line",
                    action_type="add_quotation_line",
                    target_quote_id=quote.id,
                    quantity=2,
                ),
            )
            quote = await db.get(Quote, quote.id)
            item = await db.scalar(select(QuoteItem).where(QuoteItem.quote_id == quote.id))
            assert item.product_id == product_id
            assert item.unit_price == Decimal("125.0000")
            assert quote.grand_total == Decimal("250.00")
            assert result.before_values["grand_total"] == "0"
            assert result.after_values["grand_total"] == "250.00"

    asyncio.run(scenario())
