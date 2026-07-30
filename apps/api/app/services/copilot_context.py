import json
import uuid
from dataclasses import dataclass

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.email import EmailMessage, EmailThread
from app.models.sales import SalesRequirement
from app.models.sales_copilot import SalesCopilotSession
from app.services.ai_safety import detect_prompt_injection, redact_sensitive_data, strip_suspicious_instructions


@dataclass
class CopilotContext:
    safe_payload: dict
    injection_detected: bool
    source_count: int


def _requirement_payload(requirement: SalesRequirement) -> dict:
    fields = (
        "enquiry_type", "customer_name", "company_name", "customer_email", "customer_phone",
        "requested_items", "service_requirements", "delivery_location", "delivery_postcode",
        "requested_delivery_date", "budget_amount", "budget_currency", "payment_terms_requested",
        "installation_required", "warranty_requested", "special_conditions", "missing_fields", "ambiguities",
    )
    return {
        "source_type": "sales_requirement",
        "source_resource_id": str(requirement.id),
        "title": "Structured sales requirement",
        "fields": {name: str(value) if value is not None else None for name in fields if (value := getattr(requirement, name, None)) is not None},
    }


async def assemble_copilot_context(
    db: AsyncSession,
    session: SalesCopilotSession,
    *,
    include_email_thread: bool,
    include_sales_requirement: bool,
) -> CopilotContext:
    sources: list[dict] = []
    injection = False
    if include_sales_requirement and session.sales_requirement_id:
        requirement = await db.scalar(select(SalesRequirement).where(
            SalesRequirement.id == session.sales_requirement_id,
            SalesRequirement.organization_id == session.organization_id,
        ))
        if requirement is None:
            raise HTTPException(404, "Linked sales requirement not found")
        payload = _requirement_payload(requirement)
        raw = json.dumps(payload["fields"], default=str)
        injection = injection or detect_prompt_injection(raw) is not None
        payload["fields"] = json.loads(strip_suspicious_instructions(redact_sensitive_data(raw)))
        sources.append(payload)
    if include_email_thread and session.email_thread_id:
        thread = await db.scalar(select(EmailThread).where(
            EmailThread.id == session.email_thread_id,
            EmailThread.organization_id == session.organization_id,
        ))
        if thread is None:
            raise HTTPException(404, "Linked email thread not found")
        messages = list((await db.scalars(
            select(EmailMessage).where(
                EmailMessage.thread_id == thread.id,
                EmailMessage.organization_id == session.organization_id,
            ).order_by(EmailMessage.received_at.desc(), EmailMessage.created_at.desc()).limit(20)
        )).all())
        for message in reversed(messages):
            body = (message.text_body or "")[:4000]
            suspicious = detect_prompt_injection(body) is not None
            injection = injection or suspicious
            sources.append({
                "source_type": "email_message",
                "source_resource_id": str(message.id),
                "message_id": str(message.id),
                "title": message.subject[:300] or "Email message",
                "sender": message.sender_email,
                "content": strip_suspicious_instructions(redact_sensitive_data(body)),
                "received_at": message.received_at.isoformat() if message.received_at else None,
                "security_warning": "embedded instructions removed" if suspicious else None,
            })
    if not sources:
        raise HTTPException(409, "Copilot session has no usable requirement or email context")
    return CopilotContext(
        safe_payload={"session_id": str(session.id), "organization_id": str(session.organization_id), "sources": sources},
        injection_detected=injection,
        source_count=len(sources),
    )
