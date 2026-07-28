from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.models.customer import Customer
from app.models.organization import Organization
from app.models.product import Product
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
    return DashboardSummary(
        total_customers=total_customers or 0,
        active_customers=active_customers or 0,
        total_products=total_products or 0,
        active_products=active_products or 0,
        current_user=user,
        organization_name=organization_name or "",
    )
