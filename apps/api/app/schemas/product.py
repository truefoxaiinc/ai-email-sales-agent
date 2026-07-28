import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class ProductBase(BaseModel):
    sku: str = Field(min_length=1, max_length=50)
    name: str = Field(min_length=1, max_length=200)
    description: str | None = None
    category: str | None = Field(default=None, max_length=100)
    unit: str = Field(default="each", min_length=1, max_length=50)
    is_active: bool = True


class ProductCreate(ProductBase):
    pass


class ProductUpdate(BaseModel):
    sku: str | None = Field(default=None, min_length=1, max_length=50)
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    category: str | None = Field(default=None, max_length=100)
    unit: str | None = Field(default=None, min_length=1, max_length=50)
    is_active: bool | None = None


class ProductResponse(ProductBase):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    created_at: datetime
    updated_at: datetime


class PriceBase(BaseModel):
    currency: str = Field(min_length=3, max_length=3)
    unit_price: Decimal = Field(ge=0, max_digits=18, decimal_places=4)
    minimum_quantity: int = Field(default=1, ge=1)
    effective_from: date
    effective_until: date | None = None
    is_active: bool = True

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value: str) -> str:
        if not value.isalpha():
            raise ValueError("Currency must be a three-letter code")
        return value.upper()

    @model_validator(mode="after")
    def validate_dates(self) -> "PriceBase":
        if self.effective_until and self.effective_until < self.effective_from:
            raise ValueError("effective_until cannot be earlier than effective_from")
        return self


class PriceCreate(PriceBase):
    pass


class PriceUpdate(BaseModel):
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    unit_price: Decimal | None = Field(default=None, ge=0, max_digits=18, decimal_places=4)
    minimum_quantity: int | None = Field(default=None, ge=1)
    effective_from: date | None = None
    effective_until: date | None = None
    is_active: bool | None = None

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value: str | None) -> str | None:
        if value is not None and not value.isalpha():
            raise ValueError("Currency must be a three-letter code")
        return value.upper() if value else value


class PriceResponse(PriceBase):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    product_id: uuid.UUID
    is_current: bool
    created_at: datetime
    updated_at: datetime
