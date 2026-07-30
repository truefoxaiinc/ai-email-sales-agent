import uuid
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.api.dependencies import get_current_user, require_roles
from app.db.session import get_db
from app.models.product import Product, ProductPrice
from app.models.user import User, UserRole
from app.repositories.products import ProductRepository
from app.schemas.common import Page
from app.schemas.product import (
    PriceCreate,
    PriceResponse,
    PriceUpdate,
    ProductCreate,
    ProductResponse,
    ProductUpdate,
)
from app.models.knowledge import KnowledgeSource, KnowledgeSourceStatus
from app.schemas.knowledge import KnowledgeSearchRequest, KnowledgeSearchResponse, KnowledgeSourceResponse
from app.services.knowledge_retrieval import search_knowledge

router = APIRouter(tags=["products"])
write_roles = (UserRole.ADMIN, UserRole.SALES_MANAGER)


@router.get("/products/{product_id}/knowledge", response_model=list[KnowledgeSourceResponse])
async def product_knowledge(product_id: uuid.UUID, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> list[KnowledgeSource]:
    if not await db.scalar(select(Product.id).where(Product.id == product_id, Product.organization_id == user.organization_id)):
        raise HTTPException(404, "Product not found")
    return list((await db.scalars(select(KnowledgeSource).where(
        KnowledgeSource.organization_id == user.organization_id,
        KnowledgeSource.product_id == product_id,
        KnowledgeSource.status == KnowledgeSourceStatus.INDEXED,
        KnowledgeSource.deleted_at.is_(None),
    ).order_by(KnowledgeSource.created_at.desc()))).all())


@router.post("/products/{product_id}/knowledge/search", response_model=KnowledgeSearchResponse)
async def search_product_knowledge(product_id: uuid.UUID, payload: KnowledgeSearchRequest, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> KnowledgeSearchResponse:
    if not await db.scalar(select(Product.id).where(Product.id == product_id, Product.organization_id == user.organization_id)):
        raise HTTPException(404, "Product not found")
    return await search_knowledge(db, user.organization_id, user.id, payload.model_copy(update={"product_id": product_id}))


async def commit_or_conflict(db: AsyncSession, message: str) -> None:
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status_code=409, detail=message) from None


def price_response(price: ProductPrice) -> PriceResponse:
    today = date.today()
    current = (
        price.is_active
        and price.effective_from <= today
        and (price.effective_until is None or price.effective_until >= today)
    )
    return PriceResponse.model_validate(
        {**price.__dict__, "is_current": current}
    )


@router.get("/products", response_model=Page[ProductResponse])
async def list_products(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    search: str | None = Query(default=None, max_length=200),
    is_active: bool | None = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Page[ProductResponse]:
    items, total = await ProductRepository(db, user.organization_id).list_products(
        page, page_size, search, is_active
    )
    return Page(items=items, total=total, page=page, page_size=page_size)


@router.post("/products", response_model=ProductResponse, status_code=status.HTTP_201_CREATED)
async def create_product(
    payload: ProductCreate,
    user: User = Depends(require_roles(*write_roles)),
    db: AsyncSession = Depends(get_db),
) -> Product:
    product = Product(organization_id=user.organization_id, **payload.model_dump())
    db.add(product)
    await commit_or_conflict(db, "SKU already exists in this organization")
    await db.refresh(product)
    return product


@router.get("/products/{product_id}", response_model=ProductResponse)
async def get_product(
    product_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Product:
    product = await ProductRepository(db, user.organization_id).get(product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    return product


@router.patch("/products/{product_id}", response_model=ProductResponse)
async def update_product(
    product_id: uuid.UUID,
    payload: ProductUpdate,
    user: User = Depends(require_roles(*write_roles)),
    db: AsyncSession = Depends(get_db),
) -> Product:
    product = await ProductRepository(db, user.organization_id).get(product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(product, field, value)
    await commit_or_conflict(db, "SKU already exists in this organization")
    await db.refresh(product)
    return product


@router.delete("/products/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_product(
    product_id: uuid.UUID,
    user: User = Depends(require_roles(*write_roles)),
    db: AsyncSession = Depends(get_db),
) -> None:
    product = await ProductRepository(db, user.organization_id).get(product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    await db.delete(product)
    await db.commit()


@router.get("/products/{product_id}/prices", response_model=list[PriceResponse])
async def list_prices(
    product_id: uuid.UUID,
    current_only: bool = False,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[PriceResponse]:
    repository = ProductRepository(db, user.organization_id)
    if await repository.get(product_id) is None:
        raise HTTPException(status_code=404, detail="Product not found")
    prices = await repository.list_prices(product_id, current_only)
    return [price_response(price) for price in prices]


@router.post(
    "/products/{product_id}/prices",
    response_model=PriceResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_price(
    product_id: uuid.UUID,
    payload: PriceCreate,
    user: User = Depends(require_roles(*write_roles)),
    db: AsyncSession = Depends(get_db),
) -> PriceResponse:
    repository = ProductRepository(db, user.organization_id)
    if await repository.get(product_id) is None:
        raise HTTPException(status_code=404, detail="Product not found")
    price = ProductPrice(
        organization_id=user.organization_id,
        product_id=product_id,
        **payload.model_dump(),
    )
    db.add(price)
    await db.commit()
    await db.refresh(price)
    return price_response(price)


@router.patch("/product-prices/{price_id}", response_model=PriceResponse)
async def update_price(
    price_id: uuid.UUID,
    payload: PriceUpdate,
    user: User = Depends(require_roles(*write_roles)),
    db: AsyncSession = Depends(get_db),
) -> PriceResponse:
    price = await ProductRepository(db, user.organization_id).get_price(price_id)
    if price is None:
        raise HTTPException(status_code=404, detail="Product price not found")
    values = payload.model_dump(exclude_unset=True)
    effective_from = values.get("effective_from", price.effective_from)
    effective_until = values.get("effective_until", price.effective_until)
    if effective_until and effective_until < effective_from:
        raise HTTPException(
            status_code=422,
            detail="effective_until cannot be earlier than effective_from",
        )
    for field, value in values.items():
        setattr(price, field, value)
    await db.commit()
    await db.refresh(price)
    return price_response(price)


@router.delete("/product-prices/{price_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_price(
    price_id: uuid.UUID,
    user: User = Depends(require_roles(*write_roles)),
    db: AsyncSession = Depends(get_db),
) -> None:
    price = await ProductRepository(db, user.organization_id).get_price(price_id)
    if price is None:
        raise HTTPException(status_code=404, detail="Product price not found")
    await db.delete(price)
    await db.commit()
