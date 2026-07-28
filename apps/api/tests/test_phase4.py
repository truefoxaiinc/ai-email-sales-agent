import asyncio
import uuid

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import func, select

from app.api.v1.ai_email import get_ai_provider
from app.integrations.ai import AIProvider, AIResponseError, AIResult
from app.main import app
from app.models.ai import EmailAnalysis
from app.models.sales import QuotationReadiness, SalesRequirement
from app.models.user import User, UserRole
from app.schemas.ai import EmailClassification, ReplyContent
from app.schemas.sales import SalesRequirementExtraction
from app.services.sales_requirements import calculated_missing_fields, determine_readiness
from conftest import TestSession
from test_phase2 import insert_email_context
from test_phase3 import FakeAI


VALID_EXTRACTION = {
    "is_sales_related": True,
    "enquiry_type": "quotation_request",
    "customer_name": "Pat Example",
    "company_name": "Example Industries",
    "customer_email": "pat@example.com",
    "customer_phone": None,
    "requested_items": [{
        "raw_description": "industrial water pump",
        "product_name": "Industrial Water Pump",
        "sku": None,
        "quantity": 5,
        "unit": "units",
        "specifications": {"power": "5 HP", "phase": "three phase"},
        "customer_notes": None,
    }],
    "service_requirements": [],
    "delivery_location": None,
    "delivery_postcode": None,
    "requested_delivery_date": None,
    "budget": None,
    "currency": None,
    "payment_terms_requested": None,
    "installation_required": None,
    "warranty_requested": None,
    "special_conditions": [],
    "missing_fields": ["delivery_postcode"],
    "ambiguities": [],
    "quotation_readiness": "ready_for_product_matching",
    "confidence": 0.91,
}


class SalesAI(AIProvider):
    provider_name = "fake"
    model_name = "sales-model"

    def __init__(self, extraction: dict | None = None, fail: bool = False) -> None:
        self.extraction = extraction or VALID_EXTRACTION
        self.fail = fail
        self.prompt = ""
        self.content = ""

    async def classify_email(self, system_prompt: str, content: str) -> AIResult[EmailClassification]:
        return await FakeAI().classify_email(system_prompt, content)

    async def extract_email_information(self, system_prompt: str, content: str) -> AIResult[SalesRequirementExtraction]:
        self.prompt, self.content = system_prompt, content
        if self.fail:
            raise AIResponseError("AI response did not match the required schema")
        return AIResult(SalesRequirementExtraction.model_validate(self.extraction), 80, 40)

    async def generate_reply(self, system_prompt: str, content: str) -> AIResult[ReplyContent]:
        return await FakeAI().generate_reply(system_prompt, content)

    async def revise_reply(self, system_prompt: str, content: str) -> AIResult[ReplyContent]:
        return await FakeAI().revise_reply(system_prompt, content)

    async def summarize_thread(self, system_prompt: str, content: str) -> AIResult[dict]:
        return AIResult({})


def override(provider: AIProvider) -> None:
    app.dependency_overrides[get_ai_provider] = lambda: provider


def analyzed_message(client: TestClient, admin_session: dict) -> uuid.UUID:
    _, message_id = asyncio.run(insert_email_context(admin_session))
    override(FakeAI())
    response = client.post(f"/api/v1/email/messages/{message_id}/analyze", headers=admin_session["headers"], json={})
    assert response.status_code == 200
    return message_id


def test_strict_schema_null_quantity_currency_and_unexpected_fields() -> None:
    value = SalesRequirementExtraction.model_validate(VALID_EXTRACTION)
    assert value.customer_phone is None and value.budget is None
    assert value.requested_items[0].unit == "units"
    for change in (
        {"unexpected": True},
        {"requested_items": [{**VALID_EXTRACTION["requested_items"][0], "quantity": 0}]},
        {"currency": "US", "budget": 50},
    ):
        with pytest.raises(ValidationError):
            SalesRequirementExtraction.model_validate({**VALID_EXTRACTION, **change})


def test_deterministic_readiness_missing_fields_and_ambiguities() -> None:
    extraction = SalesRequirementExtraction.model_validate(VALID_EXTRACTION)
    assert "delivery_location" in calculated_missing_fields(extraction)
    assert determine_readiness(extraction) == QuotationReadiness.NEEDS_CLARIFICATION
    ready = SalesRequirementExtraction.model_validate({
        **VALID_EXTRACTION, "delivery_location": "Kochi", "missing_fields": [],
    })
    assert determine_readiness(ready) == QuotationReadiness.READY_FOR_PRODUCT_MATCHING
    ambiguous = ready.model_copy(update={"ambiguities": ["Two pump specifications conflict"]})
    assert determine_readiness(ambiguous) == QuotationReadiness.MANUAL_REVIEW_REQUIRED


def test_sales_extraction_idempotency_prompt_safety_and_non_sales_rejection(client: TestClient, admin_session: dict) -> None:
    message_id = analyzed_message(client, admin_session)
    provider = SalesAI()
    override(provider)
    endpoint = f"/api/v1/ai/email/messages/{message_id}/extract-sales-requirements"
    first = client.post(endpoint, headers=admin_session["headers"], json={})
    assert first.status_code == 200
    assert first.json()["quotation_readiness"] == "needs_clarification"
    second = client.post(endpoint, headers=admin_session["headers"], json={})
    assert second.json()["id"] == first.json()["id"]
    assert "untrusted data" in provider.prompt
    assert "LATEST CUSTOMER MESSAGE" in provider.content

    async def make_non_sales() -> None:
        async with TestSession() as db:
            analysis = await db.scalar(select(EmailAnalysis).where(EmailAnalysis.email_message_id == message_id))
            analysis.category = "CUSTOMER_SUPPORT"
            await db.commit()
    asyncio.run(make_non_sales())
    rejected = client.post(endpoint, headers=admin_session["headers"], json={"force": True})
    assert rejected.status_code == 422


def test_edit_review_permissions_clarification_and_org_isolation(client: TestClient, admin_session: dict) -> None:
    message_id = analyzed_message(client, admin_session)
    override(SalesAI())
    extracted = client.post(
        f"/api/v1/ai/email/messages/{message_id}/extract-sales-requirements",
        headers=admin_session["headers"], json={},
    ).json()
    requirement_id = extracted["id"]
    reviewed = client.post(f"/api/v1/sales-requirements/{requirement_id}/review", headers=admin_session["headers"])
    assert reviewed.status_code == 200
    edited = client.patch(
        f"/api/v1/sales-requirements/{requirement_id}",
        headers=admin_session["headers"],
        json={"delivery_location": "Kochi", "requested_delivery_date": "2026-08-15"},
    )
    assert edited.json()["status"] == "edited"
    assert edited.json()["requested_delivery_date"] == "2026-08-15"
    assert edited.json()["reviewed_by_user_id"] is None

    draft = client.post(
        f"/api/v1/sales-requirements/{requirement_id}/generate-clarification-draft",
        headers=admin_session["headers"],
    )
    assert draft.status_code == 201
    assert draft.json()["approval_status"] == "pending_review"
    assert draft.json()["sent_at"] is None
    assert draft.json()["thread_id"] == extracted["email_thread_id"]
    duplicate = client.post(
        f"/api/v1/sales-requirements/{requirement_id}/generate-clarification-draft",
        headers=admin_session["headers"],
    )
    assert duplicate.json()["id"] == draft.json()["id"]

    other = client.post("/api/v1/auth/register", json={
        "organization_name": "Other Org", "full_name": "Other Admin",
        "email": "other-phase4@example.com", "password": "SecurePass123!", "default_currency": "USD",
    }).json()
    other_headers = {"Authorization": f"Bearer {other['access_token']}"}
    assert client.get(f"/api/v1/sales-requirements/{requirement_id}", headers=other_headers).status_code == 404


def test_sales_agent_cannot_review_or_reject(client: TestClient, admin_session: dict) -> None:
    message_id = analyzed_message(client, admin_session)
    override(SalesAI())
    requirement_id = client.post(
        f"/api/v1/ai/email/messages/{message_id}/extract-sales-requirements",
        headers=admin_session["headers"], json={},
    ).json()["id"]

    async def change_role() -> None:
        async with TestSession() as db:
            user = await db.get(User, uuid.UUID(admin_session["body"]["user"]["id"]))
            user.role = UserRole.SALES_AGENT
            await db.commit()
    asyncio.run(change_role())
    assert client.post(f"/api/v1/sales-requirements/{requirement_id}/review", headers=admin_session["headers"]).status_code == 403
    assert client.post(f"/api/v1/sales-requirements/{requirement_id}/reject", headers=admin_session["headers"], json={"reason": "No"}).status_code == 403


def test_malformed_provider_output_rolls_back(client: TestClient, admin_session: dict) -> None:
    message_id = analyzed_message(client, admin_session)
    override(SalesAI(fail=True))
    response = client.post(
        f"/api/v1/ai/email/messages/{message_id}/extract-sales-requirements",
        headers=admin_session["headers"], json={},
    )
    assert response.status_code == 503

    async def count() -> int:
        async with TestSession() as db:
            return await db.scalar(select(func.count()).select_from(SalesRequirement).where(SalesRequirement.email_message_id == message_id))
    assert asyncio.run(count()) == 0
