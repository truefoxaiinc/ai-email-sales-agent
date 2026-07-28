import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.customer import Customer, CustomerContact


class CustomerRepository:
    def __init__(self, db: AsyncSession, organization_id: uuid.UUID) -> None:
        self.db = db
        self.organization_id = organization_id

    async def list_customers(
        self,
        page: int,
        page_size: int,
        search: str | None,
        is_active: bool | None,
    ) -> tuple[list[Customer], int]:
        filters = [Customer.organization_id == self.organization_id]
        if search:
            term = f"%{search}%"
            filters.append(
                or_(
                    Customer.company_name.ilike(term),
                    Customer.customer_code.ilike(term),
                    Customer.email.ilike(term),
                )
            )
        if is_active is not None:
            filters.append(Customer.is_active == is_active)
        total = await self.db.scalar(select(func.count(Customer.id)).where(*filters))
        items = (
            await self.db.scalars(
                select(Customer)
                .where(*filters)
                .order_by(Customer.company_name)
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        ).all()
        return list(items), total or 0

    async def get(self, customer_id: uuid.UUID) -> Customer | None:
        return await self.db.scalar(
            select(Customer).where(
                Customer.id == customer_id,
                Customer.organization_id == self.organization_id,
            )
        )

    async def get_contact(self, contact_id: uuid.UUID) -> CustomerContact | None:
        return await self.db.scalar(
            select(CustomerContact).where(
                CustomerContact.id == contact_id,
                CustomerContact.organization_id == self.organization_id,
            )
        )

    async def list_contacts(self, customer_id: uuid.UUID) -> list[CustomerContact]:
        return list(
            (
                await self.db.scalars(
                    select(CustomerContact)
                    .where(
                        CustomerContact.customer_id == customer_id,
                        CustomerContact.organization_id == self.organization_id,
                    )
                    .order_by(CustomerContact.is_primary.desc(), CustomerContact.full_name)
                )
            ).all()
        )
