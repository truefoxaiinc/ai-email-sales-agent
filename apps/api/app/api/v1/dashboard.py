from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.models.customer import Customer
from app.models.email import EmailMessage, EmailThread
from app.models.organization import Organization
from app.models.product import Product
from app.models.quote import Quote, QuoteStatus
from app.models.user import User
from app.schemas.dashboard import DashboardSummary

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/summary", response_model=DashboardSummary)
async def summary(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DashboardSummary:
    organization_name = await db.scalar(
        select(Organization.name).where(Organization.id == user.organization_id)
    )
    total_customers = await db.scalar(
        select(func.count(Customer.id)).where(
            Customer.organization_id == user.organization_id
        )
    )
    active_customers = await db.scalar(
        select(func.count(Customer.id)).where(
            Customer.organization_id == user.organization_id,
            Customer.is_active.is_(True),
        )
    )
    total_products = await db.scalar(
        select(func.count(Product.id)).where(
            Product.organization_id == user.organization_id
        )
    )
    active_products = await db.scalar(
        select(func.count(Product.id)).where(
            Product.organization_id == user.organization_id,
            Product.is_active.is_(True),
        )
    )
    total_emails = await db.scalar(select(func.count(EmailMessage.id)).where(EmailMessage.organization_id == user.organization_id))
    unread_threads = await db.scalar(select(func.count(EmailThread.id)).where(EmailThread.organization_id == user.organization_id, EmailThread.unread.is_(True)))
    total_quotes = await db.scalar(select(func.count(Quote.id)).where(Quote.organization_id == user.organization_id))
    approved_quote_value = await db.scalar(select(func.coalesce(func.sum(Quote.grand_total), 0)).where(Quote.organization_id == user.organization_id, Quote.status.in_((QuoteStatus.APPROVED, QuoteStatus.SENT))))
    return DashboardSummary(
        total_customers=total_customers or 0,
        active_customers=active_customers or 0,
        total_products=total_products or 0,
        active_products=active_products or 0,
        current_user=user,
        organization_name=organization_name or "",
        total_emails=total_emails or 0,
        unread_threads=unread_threads or 0,
        total_quotes=total_quotes or 0,
        approved_quote_value=float(approved_quote_value or 0),
    )
