import enum
import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Boolean, Date, DateTime, Enum, Float, ForeignKey, Index, JSON, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.base import TimestampMixin, UUIDPrimaryKeyMixin


class SalesEnquiryType(str, enum.Enum):
    SALES_ENQUIRY = "sales_enquiry"
    QUOTATION_REQUEST = "quotation_request"
    PRODUCT_ENQUIRY = "product_enquiry"
    SERVICE_ENQUIRY = "service_enquiry"
    PRICING_ENQUIRY = "pricing_enquiry"
    BULK_ORDER_ENQUIRY = "bulk_order_enquiry"
    RENEWAL_ENQUIRY = "renewal_enquiry"


class QuotationReadiness(str, enum.Enum):
    NOT_SALES_RELATED = "not_sales_related"
    INSUFFICIENT_INFORMATION = "insufficient_information"
    NEEDS_CLARIFICATION = "needs_clarification"
    READY_FOR_PRODUCT_MATCHING = "ready_for_product_matching"
    MANUAL_REVIEW_REQUIRED = "manual_review_required"


class SalesRequirementStatus(str, enum.Enum):
    EXTRACTED = "extracted"
    EDITED = "edited"
    REVIEWED = "reviewed"
    REJECTED = "rejected"


class SalesRequirement(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "sales_requirements"
    __table_args__ = (
        Index("ix_sales_requirements_org_message", "organization_id", "email_message_id"),
        Index("ix_sales_requirements_org_status", "organization_id", "status"),
        Index("ix_sales_requirements_org_readiness", "organization_id", "quotation_readiness"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    email_thread_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("email_threads.id", ondelete="CASCADE"), index=True)
    email_message_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("email_messages.id", ondelete="CASCADE"), index=True)
    ai_analysis_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("email_analyses.id", ondelete="RESTRICT"), index=True)
    enquiry_type: Mapped[SalesEnquiryType] = mapped_column(Enum(SalesEnquiryType, name="sales_enquiry_type"))
    customer_name: Mapped[str | None] = mapped_column(String(320))
    company_name: Mapped[str | None] = mapped_column(String(320))
    customer_email: Mapped[str | None] = mapped_column(String(320))
    customer_phone: Mapped[str | None] = mapped_column(String(50))
    requested_items: Mapped[list[dict]] = mapped_column(JSON, default=list)
    service_requirements: Mapped[list[dict]] = mapped_column(JSON, default=list)
    delivery_location: Mapped[str | None] = mapped_column(String(500))
    delivery_postcode: Mapped[str | None] = mapped_column(String(30))
    requested_delivery_date: Mapped[date | None] = mapped_column(Date)
    budget_amount: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    budget_currency: Mapped[str | None] = mapped_column(String(3))
    payment_terms_requested: Mapped[str | None] = mapped_column(String(500))
    installation_required: Mapped[bool | None] = mapped_column(Boolean)
    warranty_requested: Mapped[bool | None] = mapped_column(Boolean)
    special_conditions: Mapped[list[str]] = mapped_column(JSON, default=list)
    missing_fields: Mapped[list[str]] = mapped_column(JSON, default=list)
    ambiguities: Mapped[list[str]] = mapped_column(JSON, default=list)
    quotation_readiness: Mapped[QuotationReadiness] = mapped_column(Enum(QuotationReadiness, name="quotation_readiness"))
    confidence: Mapped[float] = mapped_column(Float)
    extraction_version: Mapped[str] = mapped_column(String(50))
    status: Mapped[SalesRequirementStatus] = mapped_column(Enum(SalesRequirementStatus, name="sales_requirement_status"), index=True)
    reviewed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    clarification_draft_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("ai_reply_drafts.id", ondelete="SET NULL"))
