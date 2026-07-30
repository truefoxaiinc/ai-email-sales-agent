import uuid

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.customer import Customer, CustomerContact
from app.models.email import EmailThread
from app.models.quote import Quote
from app.models.sales import SalesRequirement
from app.models.sales_copilot import SalesCopilotSession
from app.schemas.sales_copilot import CopilotSessionCreate


async def _require_tenant_resource(
    db: AsyncSession, model: type, resource_id: uuid.UUID | None, organization_id: uuid.UUID
) -> None:
    if resource_id is None:
        return
    resource = await db.scalar(
        select(model).where(model.id == resource_id, model.organization_id == organization_id)
    )
    if resource is None:
        raise HTTPException(404, "Linked resource not found")


async def validate_session_links(
    db: AsyncSession, organization_id: uuid.UUID, payload: CopilotSessionCreate
) -> None:
    for model, resource_id in (
        (Customer, payload.customer_id),
        (CustomerContact, payload.customer_contact_id),
        (EmailThread, payload.email_thread_id),
        (SalesRequirement, payload.sales_requirement_id),
        (Quote, payload.quotation_id),
    ):
        await _require_tenant_resource(db, model, resource_id, organization_id)


async def get_session(
    db: AsyncSession, organization_id: uuid.UUID, session_id: uuid.UUID
) -> SalesCopilotSession:
    session = await db.scalar(
        select(SalesCopilotSession).where(
            SalesCopilotSession.id == session_id,
            SalesCopilotSession.organization_id == organization_id,
        )
    )
    if session is None:
        raise HTTPException(404, "Copilot session not found")
    return session
