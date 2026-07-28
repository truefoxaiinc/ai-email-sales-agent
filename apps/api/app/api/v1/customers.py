import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, require_roles
from app.db.session import get_db
from app.models.customer import Customer, CustomerContact
from app.models.user import User, UserRole
from app.repositories.customers import CustomerRepository
from app.schemas.common import Page
from app.schemas.customer import (
    ContactCreate,
    ContactResponse,
    ContactUpdate,
    CustomerCreate,
    CustomerResponse,
    CustomerUpdate,
)

router = APIRouter(tags=["customers"])
write_roles = (UserRole.ADMIN, UserRole.SALES_MANAGER)


async def commit_or_conflict(db: AsyncSession, message: str) -> None:
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status_code=409, detail=message) from None


@router.get("/customers", response_model=Page[CustomerResponse])
async def list_customers(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    search: str | None = Query(default=None, max_length=200),
    is_active: bool | None = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Page[CustomerResponse]:
    items, total = await CustomerRepository(db, user.organization_id).list_customers(
        page, page_size, search, is_active
    )
    return Page(items=items, total=total, page=page, page_size=page_size)


@router.post("/customers", response_model=CustomerResponse, status_code=status.HTTP_201_CREATED)
async def create_customer(
    payload: CustomerCreate,
    user: User = Depends(require_roles(*write_roles)),
    db: AsyncSession = Depends(get_db),
) -> Customer:
    customer = Customer(organization_id=user.organization_id, **payload.model_dump())
    db.add(customer)
    await commit_or_conflict(db, "Customer code already exists in this organization")
    await db.refresh(customer)
    return customer


@router.get("/customers/{customer_id}", response_model=CustomerResponse)
async def get_customer(
    customer_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Customer:
    customer = await CustomerRepository(db, user.organization_id).get(customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    return customer


@router.patch("/customers/{customer_id}", response_model=CustomerResponse)
async def update_customer(
    customer_id: uuid.UUID,
    payload: CustomerUpdate,
    user: User = Depends(require_roles(*write_roles)),
    db: AsyncSession = Depends(get_db),
) -> Customer:
    customer = await CustomerRepository(db, user.organization_id).get(customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(customer, field, value)
    await commit_or_conflict(db, "Customer code already exists in this organization")
    await db.refresh(customer)
    return customer


@router.delete("/customers/{customer_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_customer(
    customer_id: uuid.UUID,
    user: User = Depends(require_roles(*write_roles)),
    db: AsyncSession = Depends(get_db),
) -> None:
    customer = await CustomerRepository(db, user.organization_id).get(customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    await db.delete(customer)
    await db.commit()


@router.get("/customers/{customer_id}/contacts", response_model=list[ContactResponse])
async def list_contacts(
    customer_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[CustomerContact]:
    repository = CustomerRepository(db, user.organization_id)
    if await repository.get(customer_id) is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    return await repository.list_contacts(customer_id)


@router.post(
    "/customers/{customer_id}/contacts",
    response_model=ContactResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_contact(
    customer_id: uuid.UUID,
    payload: ContactCreate,
    user: User = Depends(require_roles(*write_roles)),
    db: AsyncSession = Depends(get_db),
) -> CustomerContact:
    repository = CustomerRepository(db, user.organization_id)
    if await repository.get(customer_id) is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    contact = CustomerContact(
        organization_id=user.organization_id,
        customer_id=customer_id,
        **payload.model_dump(),
    )
    db.add(contact)
    await db.commit()
    await db.refresh(contact)
    return contact


@router.patch("/customer-contacts/{contact_id}", response_model=ContactResponse)
async def update_contact(
    contact_id: uuid.UUID,
    payload: ContactUpdate,
    user: User = Depends(require_roles(*write_roles)),
    db: AsyncSession = Depends(get_db),
) -> CustomerContact:
    contact = await CustomerRepository(db, user.organization_id).get_contact(contact_id)
    if contact is None:
        raise HTTPException(status_code=404, detail="Customer contact not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(contact, field, value)
    await db.commit()
    await db.refresh(contact)
    return contact


@router.delete("/customer-contacts/{contact_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_contact(
    contact_id: uuid.UUID,
    user: User = Depends(require_roles(*write_roles)),
    db: AsyncSession = Depends(get_db),
) -> None:
    contact = await CustomerRepository(db, user.organization_id).get_contact(contact_id)
    if contact is None:
        raise HTTPException(status_code=404, detail="Customer contact not found")
    await db.delete(contact)
    await db.commit()
