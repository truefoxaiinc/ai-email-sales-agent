import asyncio
from datetime import date
from decimal import Decimal

from sqlalchemy import select

from app.core.security import hash_password
from app.db.session import AsyncSessionFactory
from app.models.customer import Customer
from app.models.organization import Organization
from app.models.product import Product, ProductPrice
from app.models.user import User, UserRole


async def seed() -> None:
    async with AsyncSessionFactory() as db:
        existing = await db.scalar(
            select(Organization).where(Organization.name == "Acme Industrial Supplies")
        )
        if existing:
            legacy_admin = await db.scalar(
                select(User).where(User.email == "admin@acme.test")
            )
            legacy_manager = await db.scalar(
                select(User).where(User.email == "manager@acme.test")
            )
            if legacy_admin:
                legacy_admin.email = "admin@example.com"
            if legacy_manager:
                legacy_manager.email = "manager@example.com"
            if legacy_admin or legacy_manager:
                await db.commit()
                print("Development seed credentials updated.")
            else:
                print("Development seed already exists; no changes made.")
            return

        organization = Organization(
            name="Acme Industrial Supplies",
            email="hello@acme.test",
            phone="+1 555 0100",
            address="100 Commerce Street",
            default_currency="USD",
        )
        db.add(organization)
        await db.flush()
        db.add_all(
            [
                User(
                    organization_id=organization.id,
                    full_name="Development Admin",
                    email="admin@example.com",
                    password_hash=hash_password("AdminPass123!"),
                    role=UserRole.ADMIN,
                ),
                User(
                    organization_id=organization.id,
                    full_name="Sales Manager",
                    email="manager@example.com",
                    password_hash=hash_password("ManagerPass123!"),
                    role=UserRole.SALES_MANAGER,
                ),
            ]
        )
        db.add_all(
            [
                Customer(organization_id=organization.id, company_name="Northwind Traders", customer_code="CUST-001", email="buying@northwind.test"),
                Customer(organization_id=organization.id, company_name="Contoso Retail", customer_code="CUST-002", email="orders@contoso.test"),
                Customer(organization_id=organization.id, company_name="Fabrikam Works", customer_code="CUST-003", email="procurement@fabrikam.test"),
            ]
        )
        products = [
            Product(organization_id=organization.id, sku="SKU-001", name="Industrial Pump", category="Equipment", unit="each"),
            Product(organization_id=organization.id, sku="SKU-002", name="Pressure Valve", category="Components", unit="each"),
            Product(organization_id=organization.id, sku="SKU-003", name="Safety Gloves", category="Safety", unit="pair"),
            Product(organization_id=organization.id, sku="SKU-004", name="Hydraulic Hose", category="Components", unit="meter"),
            Product(organization_id=organization.id, sku="SKU-005", name="Maintenance Kit", category="Service Parts", unit="kit"),
        ]
        db.add_all(products)
        await db.flush()
        prices = ["1299.00", "89.50", "18.75", "24.00", "199.00"]
        db.add_all(
            [
                ProductPrice(
                    organization_id=organization.id,
                    product_id=product.id,
                    currency="USD",
                    unit_price=Decimal(amount),
                    minimum_quantity=1,
                    effective_from=date.today(),
                )
                for product, amount in zip(products, prices, strict=True)
            ]
        )
        await db.commit()
        print("Development seed created.")


if __name__ == "__main__":
    asyncio.run(seed())
