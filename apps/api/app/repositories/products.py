import uuid
from datetime import date

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.product import Product, ProductPrice


class ProductRepository:
    def __init__(self, db: AsyncSession, organization_id: uuid.UUID) -> None:
        self.db = db
        self.organization_id = organization_id

    async def list_products(
        self,
        page: int,
        page_size: int,
        search: str | None,
        is_active: bool | None,
    ) -> tuple[list[Product], int]:
        filters = [Product.organization_id == self.organization_id]
        if search:
            term = f"%{search}%"
            filters.append(
                or_(
                    Product.name.ilike(term),
                    Product.sku.ilike(term),
                    Product.category.ilike(term),
                )
            )
        if is_active is not None:
            filters.append(Product.is_active == is_active)
        total = await self.db.scalar(select(func.count(Product.id)).where(*filters))
        items = (
            await self.db.scalars(
                select(Product)
                .where(*filters)
                .order_by(Product.name)
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        ).all()
        return list(items), total or 0

    async def get(self, product_id: uuid.UUID) -> Product | None:
        return await self.db.scalar(
            select(Product).where(
                Product.id == product_id,
                Product.organization_id == self.organization_id,
            )
        )

    async def get_price(self, price_id: uuid.UUID) -> ProductPrice | None:
        return await self.db.scalar(
            select(ProductPrice).where(
                ProductPrice.id == price_id,
                ProductPrice.organization_id == self.organization_id,
            )
        )

    async def list_prices(
        self, product_id: uuid.UUID, current_only: bool = False
    ) -> list[ProductPrice]:
        filters = [
            ProductPrice.product_id == product_id,
            ProductPrice.organization_id == self.organization_id,
        ]
        if current_only:
            today = date.today()
            filters.extend(
                [
                    ProductPrice.is_active.is_(True),
                    ProductPrice.effective_from <= today,
                    or_(
                        ProductPrice.effective_until.is_(None),
                        ProductPrice.effective_until >= today,
                    ),
                ]
            )
        return list(
            (
                await self.db.scalars(
                    select(ProductPrice)
                    .where(*filters)
                    .order_by(ProductPrice.effective_from.desc(), ProductPrice.created_at.desc())
                )
            ).all()
        )
