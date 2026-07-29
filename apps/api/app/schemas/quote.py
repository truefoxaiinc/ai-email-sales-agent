import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from app.models.quote import DiscountType, QuoteStatus

class QuoteCreate(BaseModel):
    customer_id: uuid.UUID|None=None
    customer_contact_id: uuid.UUID|None=None
    currency: str=Field(min_length=3,max_length=3)
    issue_date: date
    valid_until: date
    payment_terms: str|None=Field(default=None,max_length=2000)
    delivery_terms: str|None=Field(default=None,max_length=2000)
    warranty_terms: str|None=Field(default=None,max_length=2000)
    internal_notes: str|None=Field(default=None,max_length=5000)
    customer_notes: str|None=Field(default=None,max_length=5000)
    @field_validator("currency")
    @classmethod
    def currency_code(cls,v): 
        if not v.isalpha(): raise ValueError("Currency must be a three-letter code")
        return v.upper()
    @model_validator(mode="after")
    def dates(self):
        if self.valid_until < self.issue_date: raise ValueError("valid_until cannot be earlier than issue_date")
        return self

class QuoteUpdate(BaseModel):
    valid_until: date|None=None
    payment_terms: str|None=Field(default=None,max_length=2000)
    delivery_terms: str|None=Field(default=None,max_length=2000)
    warranty_terms: str|None=Field(default=None,max_length=2000)
    internal_notes: str|None=Field(default=None,max_length=5000)
    customer_notes: str|None=Field(default=None,max_length=5000)
    order_discount_type: DiscountType|None=None
    order_discount_value: Decimal|None=Field(default=None,ge=0)
    manual_order_discount_reason: str|None=Field(default=None,max_length=500)
    manual_delivery_charge: Decimal|None=Field(default=None,ge=0)
    manual_delivery_reason: str|None=Field(default=None,max_length=500)
    tax_rate: Decimal|None=Field(default=None,ge=0,le=100)
    delivery_method: str|None=Field(default=None,pattern="^(delivery|pickup|no_delivery)$")
    delivery_location: str|None=Field(default=None,max_length=500)
    delivery_postcode: str|None=Field(default=None,max_length=30)

class QuoteItemCreate(BaseModel):
    product_id: uuid.UUID|None=None
    name: str|None=Field(default=None,max_length=300)
    description: str|None=Field(default=None,max_length=3000)
    quantity: Decimal=Field(gt=0,max_digits=18,decimal_places=4)
    unit: str|None=Field(default=None,max_length=50)
    manual_unit_price: Decimal|None=Field(default=None,ge=0,max_digits=18,decimal_places=4)
    manual_price_reason: str|None=Field(default=None,max_length=500)
    discount_type: DiscountType|None=None
    discount_value: Decimal|None=Field(default=None,ge=0)
    manual_discount_reason: str|None=Field(default=None,max_length=500)
    sort_order: int=Field(default=0,ge=0)

class QuoteItemUpdate(BaseModel):
    product_id: uuid.UUID|None=None
    name: str|None=Field(default=None,max_length=300)
    description: str|None=Field(default=None,max_length=3000)
    quantity: Decimal|None=Field(default=None,gt=0,max_digits=18,decimal_places=4)
    unit: str|None=Field(default=None,max_length=50)
    manual_unit_price: Decimal|None=Field(default=None,ge=0,max_digits=18,decimal_places=4)
    manual_price_reason: str|None=Field(default=None,max_length=500)
    discount_type: DiscountType|None=None
    discount_value: Decimal|None=Field(default=None,ge=0)
    manual_discount_reason: str|None=Field(default=None,max_length=500)
    sort_order: int|None=Field(default=None,ge=0)

class RejectQuote(BaseModel):
    reason: str=Field(min_length=1,max_length=500)

class QuoteItemResponse(BaseModel):
    model_config=ConfigDict(from_attributes=True)
    id: uuid.UUID; product_id: uuid.UUID|None; sku_snapshot: str|None; name_snapshot: str
    description_snapshot: str|None; quantity: Decimal; unit: str; currency: str; unit_price: Decimal
    manual_unit_price: Decimal|None; manual_price_reason: str|None; price_source: str|None; discount_type: DiscountType|None
    discount_value: Decimal|None; discount_amount: Decimal; taxable_amount: Decimal; tax_rate: Decimal
    tax_amount: Decimal; line_subtotal: Decimal; line_total: Decimal; sort_order: int

class QuoteResponse(BaseModel):
    model_config=ConfigDict(from_attributes=True)
    id: uuid.UUID; organization_id: uuid.UUID; sales_requirement_id: uuid.UUID; customer_id: uuid.UUID|None
    customer_contact_id: uuid.UUID|None; email_thread_id: uuid.UUID; quote_number: str; version_number: int
    status: QuoteStatus; currency: str; issue_date: date; valid_until: date; subtotal: Decimal
    item_discount_total: Decimal; order_discount_total: Decimal; delivery_total: Decimal; tax_total: Decimal
    grand_total: Decimal; payment_terms: str|None; delivery_terms: str|None; warranty_terms: str|None
    internal_notes: str|None; customer_notes: str|None; calculation_snapshot: dict[str,Any]
    created_by_user_id: uuid.UUID; submitted_by_user_id: uuid.UUID|None; approved_by_user_id: uuid.UUID|None
    rejected_by_user_id: uuid.UUID|None; approved_at: datetime|None; rejected_at: datetime|None
    rejection_reason: str|None; sent_at: datetime|None; email_draft_id: uuid.UUID|None
    created_at: datetime; updated_at: datetime; items: list[QuoteItemResponse]=[]

class QuoteDocumentResponse(BaseModel):
    model_config=ConfigDict(from_attributes=True)
    id: uuid.UUID; quote_id: uuid.UUID; document_type: str; file_name: str; file_hash: str
    version_number: int; file_size: int; generated_at: datetime; is_final: bool

class QuoteVersionResponse(BaseModel):
    model_config=ConfigDict(from_attributes=True)
    id: uuid.UUID; quote_id: uuid.UUID; version_number: int; snapshot: dict[str,Any]
    change_summary: str|None; created_by_user_id: uuid.UUID; created_at: datetime
