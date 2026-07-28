import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.models.sales import QuotationReadiness, SalesEnquiryType, SalesRequirementStatus


class RequestedItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    raw_description: str = Field(min_length=1, max_length=2000)
    product_name: str | None = Field(default=None, max_length=500)
    sku: str | None = Field(default=None, max_length=100)
    quantity: Decimal | None = Field(default=None, gt=0)
    unit: str | None = Field(default=None, max_length=50)
    specifications: dict[str, str] = Field(default_factory=dict)
    customer_notes: str | None = Field(default=None, max_length=2000)

    @field_validator("specifications")
    @classmethod
    def valid_specifications(cls, value: dict[str, str]) -> dict[str, str]:
        if len(value) > 50 or any(not k.strip() or len(k) > 100 or len(v) > 500 for k, v in value.items()):
            raise ValueError("Specifications contain invalid keys or values")
        return {key.strip(): val.strip() for key, val in value.items()}

    @field_validator("unit")
    @classmethod
    def normalize_unit(cls, value: str | None) -> str | None:
        return value.strip().lower() if value and value.strip() else None


class ServiceRequirement(BaseModel):
    model_config = ConfigDict(extra="forbid")
    raw_description: str = Field(min_length=1, max_length=2000)
    service_name: str | None = Field(default=None, max_length=500)
    quantity: Decimal | None = Field(default=None, gt=0)
    unit: str | None = Field(default=None, max_length=50)
    specifications: dict[str, str] = Field(default_factory=dict)
    customer_notes: str | None = Field(default=None, max_length=2000)

    @field_validator("unit")
    @classmethod
    def normalize_unit(cls, value: str | None) -> str | None:
        return value.strip().lower() if value and value.strip() else None


class SalesRequirementExtraction(BaseModel):
    model_config = ConfigDict(extra="forbid")
    is_sales_related: bool
    enquiry_type: SalesEnquiryType
    customer_name: str | None = Field(default=None, max_length=320)
    company_name: str | None = Field(default=None, max_length=320)
    customer_email: EmailStr | None = None
    customer_phone: str | None = Field(default=None, max_length=50)
    requested_items: list[RequestedItem] = Field(default_factory=list, max_length=100)
    service_requirements: list[ServiceRequirement] = Field(default_factory=list, max_length=100)
    delivery_location: str | None = Field(default=None, max_length=500)
    delivery_postcode: str | None = Field(default=None, max_length=30)
    requested_delivery_date: date | None = None
    budget: Decimal | None = Field(default=None, ge=0)
    currency: str | None = None
    payment_terms_requested: str | None = Field(default=None, max_length=500)
    installation_required: bool | None = None
    warranty_requested: bool | None = None
    special_conditions: list[str] = Field(default_factory=list, max_length=50)
    missing_fields: list[str] = Field(default_factory=list, max_length=100)
    ambiguities: list[str] = Field(default_factory=list, max_length=100)
    quotation_readiness: QuotationReadiness
    confidence: float = Field(ge=0, le=1)

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip().upper()
        if len(value) != 3 or not value.isalpha():
            raise ValueError("Currency must be a three-letter code")
        return value

    @field_validator("special_conditions", "missing_fields", "ambiguities")
    @classmethod
    def clean_strings(cls, value: list[str]) -> list[str]:
        return list(dict.fromkeys(item.strip() for item in value if item.strip()))

    @model_validator(mode="after")
    def validate_budget(self) -> "SalesRequirementExtraction":
        if self.budget is not None and self.currency is None:
            raise ValueError("Currency is required when budget is provided")
        return self


class ExtractSalesRequirementsRequest(BaseModel):
    force: bool = False


class SalesRequirementUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    customer_name: str | None = Field(default=None, max_length=320)
    company_name: str | None = Field(default=None, max_length=320)
    customer_phone: str | None = Field(default=None, max_length=50)
    requested_items: list[RequestedItem] | None = Field(default=None, max_length=100)
    service_requirements: list[ServiceRequirement] | None = Field(default=None, max_length=100)
    delivery_location: str | None = Field(default=None, max_length=500)
    delivery_postcode: str | None = Field(default=None, max_length=30)
    requested_delivery_date: date | None = None
    budget_amount: Decimal | None = Field(default=None, ge=0)
    budget_currency: str | None = None
    payment_terms_requested: str | None = Field(default=None, max_length=500)
    installation_required: bool | None = None
    warranty_requested: bool | None = None
    special_conditions: list[str] | None = Field(default=None, max_length=50)
    missing_fields: list[str] | None = Field(default=None, max_length=100)
    ambiguities: list[str] | None = Field(default=None, max_length=100)

    @field_validator("budget_currency")
    @classmethod
    def currency_format(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip().upper()
        if len(value) != 3 or not value.isalpha():
            raise ValueError("Currency must be a three-letter code")
        return value

    @model_validator(mode="after")
    def validate_changes(self) -> "SalesRequirementUpdate":
        if not self.model_fields_set:
            raise ValueError("At least one field is required")
        return self


class RejectSalesRequirementRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=500)


class SalesRequirementResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    organization_id: uuid.UUID
    email_thread_id: uuid.UUID
    email_message_id: uuid.UUID
    ai_analysis_id: uuid.UUID
    enquiry_type: SalesEnquiryType
    customer_name: str | None
    company_name: str | None
    customer_email: str | None
    customer_phone: str | None
    requested_items: list[dict[str, Any]]
    service_requirements: list[dict[str, Any]]
    delivery_location: str | None
    delivery_postcode: str | None
    requested_delivery_date: date | None
    budget_amount: Decimal | None
    budget_currency: str | None
    payment_terms_requested: str | None
    installation_required: bool | None
    warranty_requested: bool | None
    special_conditions: list[str]
    missing_fields: list[str]
    ambiguities: list[str]
    quotation_readiness: QuotationReadiness
    confidence: float
    extraction_version: str
    status: SalesRequirementStatus
    reviewed_by_user_id: uuid.UUID | None
    reviewed_at: datetime | None
    clarification_draft_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime
