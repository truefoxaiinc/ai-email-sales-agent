import enum
import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Boolean, CheckConstraint, Date, DateTime, Enum, ForeignKey, Index, Integer, JSON, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.base import TimestampMixin, UUIDPrimaryKeyMixin


class QuoteStatus(str, enum.Enum):
    DRAFT="draft"; AWAITING_APPROVAL="awaiting_approval"; APPROVED="approved"; REJECTED="rejected"
    SUPERSEDED="superseded"; EXPIRED="expired"; SENT="sent"; CANCELLED="cancelled"


class DiscountType(str, enum.Enum):
    PERCENTAGE="percentage"; FIXED_AMOUNT="fixed_amount"

class DeliveryRuleType(str, enum.Enum):
    FIXED="fixed"; FREE_THRESHOLD="free_threshold"; LOCATION="location"; POSTCODE="postcode"; PICKUP="pickup"; NO_DELIVERY="no_delivery"


class QuoteCounter(Base):
    __tablename__ = "quote_counters"
    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), primary_key=True)
    year: Mapped[int] = mapped_column(Integer, primary_key=True)
    next_value: Mapped[int] = mapped_column(Integer, default=1)


class Quote(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__="quotes"
    __table_args__=(
        UniqueConstraint("organization_id","quote_number",name="uq_quote_org_number"),
        UniqueConstraint("organization_id","quote_number","version_number",name="uq_quote_org_lineage_version"),
        Index("ix_quotes_org_status","organization_id","status"),
        Index("ix_quotes_org_updated","organization_id","updated_at"),
        CheckConstraint("valid_until >= issue_date",name="ck_quote_dates"),
    )
    organization_id: Mapped[uuid.UUID]=mapped_column(ForeignKey("organizations.id",ondelete="RESTRICT"),index=True)
    sales_requirement_id: Mapped[uuid.UUID]=mapped_column(ForeignKey("sales_requirements.id",ondelete="RESTRICT"),index=True)
    customer_id: Mapped[uuid.UUID|None]=mapped_column(ForeignKey("customers.id",ondelete="RESTRICT"))
    customer_contact_id: Mapped[uuid.UUID|None]=mapped_column(ForeignKey("customer_contacts.id",ondelete="RESTRICT"))
    email_thread_id: Mapped[uuid.UUID]=mapped_column(ForeignKey("email_threads.id",ondelete="RESTRICT"))
    quote_number: Mapped[str]=mapped_column(String(30))
    version_number: Mapped[int]=mapped_column(Integer,default=1)
    status: Mapped[QuoteStatus]=mapped_column(Enum(QuoteStatus,name="quote_status"),index=True)
    currency: Mapped[str]=mapped_column(String(3))
    issue_date: Mapped[date]=mapped_column(Date)
    valid_until: Mapped[date]=mapped_column(Date)
    subtotal: Mapped[Decimal]=mapped_column(Numeric(18,2),default=0)
    item_discount_total: Mapped[Decimal]=mapped_column(Numeric(18,2),default=0)
    order_discount_total: Mapped[Decimal]=mapped_column(Numeric(18,2),default=0)
    delivery_total: Mapped[Decimal]=mapped_column(Numeric(18,2),default=0)
    tax_total: Mapped[Decimal]=mapped_column(Numeric(18,2),default=0)
    grand_total: Mapped[Decimal]=mapped_column(Numeric(18,2),default=0)
    order_discount_type: Mapped[DiscountType|None]=mapped_column(Enum(DiscountType,name="quote_discount_type"))
    order_discount_value: Mapped[Decimal|None]=mapped_column(Numeric(18,4))
    manual_order_discount_reason: Mapped[str|None]=mapped_column(String(500))
    manual_delivery_charge: Mapped[Decimal|None]=mapped_column(Numeric(18,2))
    manual_delivery_reason: Mapped[str|None]=mapped_column(String(500))
    tax_rate: Mapped[Decimal]=mapped_column(Numeric(7,4),default=0)
    delivery_method: Mapped[str] = mapped_column(String(30), default="delivery")
    delivery_location: Mapped[str | None] = mapped_column(String(500))
    delivery_postcode: Mapped[str | None] = mapped_column(String(30))
    payment_terms: Mapped[str|None]=mapped_column(Text)
    delivery_terms: Mapped[str|None]=mapped_column(Text)
    warranty_terms: Mapped[str|None]=mapped_column(Text)
    internal_notes: Mapped[str|None]=mapped_column(Text)
    customer_notes: Mapped[str|None]=mapped_column(Text)
    calculation_snapshot: Mapped[dict]=mapped_column(JSON,default=dict)
    submitted_snapshot: Mapped[dict|None]=mapped_column(JSON)
    created_by_user_id: Mapped[uuid.UUID]=mapped_column(ForeignKey("users.id",ondelete="RESTRICT"))
    submitted_by_user_id: Mapped[uuid.UUID|None]=mapped_column(ForeignKey("users.id",ondelete="RESTRICT"))
    approved_by_user_id: Mapped[uuid.UUID|None]=mapped_column(ForeignKey("users.id",ondelete="RESTRICT"))
    rejected_by_user_id: Mapped[uuid.UUID|None]=mapped_column(ForeignKey("users.id",ondelete="RESTRICT"))
    approved_at: Mapped[datetime|None]=mapped_column(DateTime(timezone=True))
    rejected_at: Mapped[datetime|None]=mapped_column(DateTime(timezone=True))
    rejection_reason: Mapped[str|None]=mapped_column(String(500))
    sent_at: Mapped[datetime|None]=mapped_column(DateTime(timezone=True))
    email_draft_id: Mapped[uuid.UUID|None]=mapped_column(ForeignKey("ai_reply_drafts.id",ondelete="SET NULL"))
    items = relationship("QuoteItem", order_by="QuoteItem.sort_order")


class QuoteItem(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__="quote_items"
    __table_args__=(Index("ix_quote_items_org_quote","organization_id","quote_id"),Index("ix_quote_items_quote_sort","quote_id","sort_order"),CheckConstraint("quantity > 0",name="ck_quote_item_quantity"),)
    organization_id: Mapped[uuid.UUID]=mapped_column(ForeignKey("organizations.id",ondelete="RESTRICT"),index=True)
    quote_id: Mapped[uuid.UUID]=mapped_column(ForeignKey("quotes.id",ondelete="RESTRICT"),index=True)
    product_id: Mapped[uuid.UUID|None]=mapped_column(ForeignKey("products.id",ondelete="RESTRICT"))
    sku_snapshot: Mapped[str|None]=mapped_column(String(50))
    name_snapshot: Mapped[str]=mapped_column(String(300))
    description_snapshot: Mapped[str|None]=mapped_column(Text)
    quantity: Mapped[Decimal]=mapped_column(Numeric(18,4))
    unit: Mapped[str]=mapped_column(String(50))
    currency: Mapped[str]=mapped_column(String(3))
    unit_price: Mapped[Decimal]=mapped_column(Numeric(18,4),default=0)
    manual_unit_price: Mapped[Decimal|None]=mapped_column(Numeric(18,4))
    manual_price_reason: Mapped[str|None]=mapped_column(String(500))
    price_source_id: Mapped[uuid.UUID|None]=mapped_column()
    price_source: Mapped[str|None]=mapped_column(String(50))
    discount_type: Mapped[DiscountType|None]=mapped_column(Enum(DiscountType,name="quote_item_discount_type"))
    discount_value: Mapped[Decimal|None]=mapped_column(Numeric(18,4))
    manual_discount_reason: Mapped[str|None]=mapped_column(String(500))
    discount_amount: Mapped[Decimal]=mapped_column(Numeric(18,2),default=0)
    taxable_amount: Mapped[Decimal]=mapped_column(Numeric(18,2),default=0)
    tax_rate: Mapped[Decimal]=mapped_column(Numeric(7,4),default=0)
    tax_amount: Mapped[Decimal]=mapped_column(Numeric(18,2),default=0)
    line_subtotal: Mapped[Decimal]=mapped_column(Numeric(18,2),default=0)
    line_total: Mapped[Decimal]=mapped_column(Numeric(18,2),default=0)
    sort_order: Mapped[int]=mapped_column(Integer,default=0)


class QuoteVersion(UUIDPrimaryKeyMixin, Base):
    __tablename__="quote_versions"
    __table_args__=(UniqueConstraint("quote_id","version_number",name="uq_quote_version"),Index("ix_quote_versions_org_quote","organization_id","quote_id"),)
    organization_id: Mapped[uuid.UUID]=mapped_column(ForeignKey("organizations.id",ondelete="RESTRICT"),index=True)
    quote_id: Mapped[uuid.UUID]=mapped_column(ForeignKey("quotes.id",ondelete="RESTRICT"),index=True)
    version_number: Mapped[int]=mapped_column(Integer)
    snapshot: Mapped[dict]=mapped_column(JSON)
    change_summary: Mapped[str|None]=mapped_column(String(500))
    created_by_user_id: Mapped[uuid.UUID]=mapped_column(ForeignKey("users.id",ondelete="RESTRICT"))
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True))


class QuoteDocument(UUIDPrimaryKeyMixin, Base):
    __tablename__="quote_documents"
    __table_args__=(UniqueConstraint("quote_id","version_number","document_type","is_final",name="uq_quote_final_document_version"),Index("ix_quote_documents_org_quote","organization_id","quote_id"),)
    organization_id: Mapped[uuid.UUID]=mapped_column(ForeignKey("organizations.id",ondelete="RESTRICT"),index=True)
    quote_id: Mapped[uuid.UUID]=mapped_column(ForeignKey("quotes.id",ondelete="RESTRICT"),index=True)
    version_number: Mapped[int]=mapped_column(Integer)
    document_type: Mapped[str]=mapped_column(String(30))
    file_name: Mapped[str]=mapped_column(String(255))
    storage_path: Mapped[str]=mapped_column(String(2048))
    file_hash: Mapped[str]=mapped_column(String(64))
    file_size: Mapped[int]=mapped_column(Integer)
    generated_by_user_id: Mapped[uuid.UUID]=mapped_column(ForeignKey("users.id",ondelete="RESTRICT"))
    generated_at: Mapped[datetime]=mapped_column(DateTime(timezone=True))
    is_final: Mapped[bool]=mapped_column(Boolean,default=True)

class CustomerPrice(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__="customer_prices"
    __table_args__=(
        Index("ix_customer_prices_lookup","organization_id","customer_id","product_id","currency"),
        CheckConstraint("unit_price >= 0",name="ck_customer_prices_nonnegative"),
        CheckConstraint("minimum_quantity > 0",name="ck_customer_prices_minimum_quantity"),
        CheckConstraint("effective_until IS NULL OR effective_until >= effective_from",name="ck_customer_prices_dates"),
        CheckConstraint("length(currency) = 3",name="ck_customer_prices_currency"),
    )
    organization_id: Mapped[uuid.UUID]=mapped_column(ForeignKey("organizations.id",ondelete="CASCADE"),index=True)
    customer_id: Mapped[uuid.UUID]=mapped_column(ForeignKey("customers.id",ondelete="CASCADE"),index=True)
    product_id: Mapped[uuid.UUID]=mapped_column(ForeignKey("products.id",ondelete="CASCADE"),index=True)
    currency: Mapped[str]=mapped_column(String(3)); unit_price: Mapped[Decimal]=mapped_column(Numeric(18,4))
    minimum_quantity: Mapped[Decimal]=mapped_column(Numeric(18,4),default=1)
    effective_from: Mapped[date]=mapped_column(Date); effective_until: Mapped[date|None]=mapped_column(Date)
    is_active: Mapped[bool]=mapped_column(Boolean,default=True)

class QuantityDiscountRule(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__="quantity_discount_rules"
    __table_args__=(
        CheckConstraint("minimum_quantity > 0",name="ck_quantity_rules_minimum"),
        CheckConstraint("maximum_quantity IS NULL OR maximum_quantity >= minimum_quantity",name="ck_quantity_rules_maximum"),
        CheckConstraint("discount_value >= 0",name="ck_quantity_rules_nonnegative"),
        CheckConstraint("effective_until IS NULL OR effective_until >= effective_from",name="ck_quantity_rules_dates"),
    )
    organization_id: Mapped[uuid.UUID]=mapped_column(ForeignKey("organizations.id",ondelete="CASCADE"),index=True)
    product_id: Mapped[uuid.UUID|None]=mapped_column(ForeignKey("products.id",ondelete="CASCADE"))
    product_category: Mapped[str|None]=mapped_column(String(100))
    minimum_quantity: Mapped[Decimal]=mapped_column(Numeric(18,4)); maximum_quantity: Mapped[Decimal|None]=mapped_column(Numeric(18,4))
    discount_type: Mapped[DiscountType]=mapped_column(Enum(DiscountType,name="pricing_rule_discount_type"))
    discount_value: Mapped[Decimal]=mapped_column(Numeric(18,4)); effective_from: Mapped[date]=mapped_column(Date); effective_until: Mapped[date|None]=mapped_column(Date)
    priority: Mapped[int]=mapped_column(Integer,default=0); is_active: Mapped[bool]=mapped_column(Boolean,default=True)

class CustomerDiscountRule(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__="customer_discount_rules"
    __table_args__=(
        CheckConstraint("discount_value >= 0",name="ck_customer_rules_nonnegative"),
        CheckConstraint("maximum_discount IS NULL OR maximum_discount >= 0",name="ck_customer_rules_maximum"),
        CheckConstraint("effective_until IS NULL OR effective_until >= effective_from",name="ck_customer_rules_dates"),
        CheckConstraint("currency IS NULL OR length(currency) = 3",name="ck_customer_rules_currency"),
    )
    organization_id: Mapped[uuid.UUID]=mapped_column(ForeignKey("organizations.id",ondelete="CASCADE"),index=True)
    customer_id: Mapped[uuid.UUID]=mapped_column(ForeignKey("customers.id",ondelete="CASCADE"),index=True)
    product_id: Mapped[uuid.UUID|None]=mapped_column(ForeignKey("products.id",ondelete="CASCADE"))
    product_category: Mapped[str|None]=mapped_column(String(100)); discount_type: Mapped[DiscountType]=mapped_column(Enum(DiscountType,name="customer_rule_discount_type"))
    discount_value: Mapped[Decimal]=mapped_column(Numeric(18,4)); maximum_discount: Mapped[Decimal|None]=mapped_column(Numeric(18,4))
    currency: Mapped[str|None]=mapped_column(String(3))
    effective_from: Mapped[date]=mapped_column(Date); effective_until: Mapped[date|None]=mapped_column(Date); priority: Mapped[int]=mapped_column(Integer,default=0); is_active: Mapped[bool]=mapped_column(Boolean,default=True)

class OrderDiscountRule(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__="order_discount_rules"
    __table_args__=(
        CheckConstraint("minimum_subtotal >= 0",name="ck_order_rules_subtotal"),
        CheckConstraint("discount_value >= 0",name="ck_order_rules_nonnegative"),
        CheckConstraint("effective_until IS NULL OR effective_until >= effective_from",name="ck_order_rules_dates"),
        CheckConstraint("length(currency) = 3",name="ck_order_rules_currency"),
    )
    organization_id: Mapped[uuid.UUID]=mapped_column(ForeignKey("organizations.id",ondelete="CASCADE"),index=True)
    minimum_subtotal: Mapped[Decimal]=mapped_column(Numeric(18,2)); discount_type: Mapped[DiscountType]=mapped_column(Enum(DiscountType,name="order_rule_discount_type"))
    discount_value: Mapped[Decimal]=mapped_column(Numeric(18,4)); currency: Mapped[str]=mapped_column(String(3))
    effective_from: Mapped[date]=mapped_column(Date); effective_until: Mapped[date|None]=mapped_column(Date); priority: Mapped[int]=mapped_column(Integer,default=0); is_active: Mapped[bool]=mapped_column(Boolean,default=True)

class TaxRule(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__="tax_rules"
    __table_args__=(
        CheckConstraint("rate >= 0 AND rate <= 100",name="ck_tax_rules_rate"),
        CheckConstraint("effective_until IS NULL OR effective_until >= effective_from",name="ck_tax_rules_dates"),
    )
    organization_id: Mapped[uuid.UUID]=mapped_column(ForeignKey("organizations.id",ondelete="CASCADE"),index=True)
    jurisdiction_label: Mapped[str]=mapped_column(String(200)); rate: Mapped[Decimal]=mapped_column(Numeric(7,4))
    product_category: Mapped[str|None]=mapped_column(String(100)); delivery_taxable: Mapped[bool]=mapped_column(Boolean,default=False)
    effective_from: Mapped[date]=mapped_column(Date); effective_until: Mapped[date|None]=mapped_column(Date); priority: Mapped[int]=mapped_column(Integer,default=0); is_active: Mapped[bool]=mapped_column(Boolean,default=True)

class DeliveryRule(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__="delivery_rules"
    __table_args__=(
        CheckConstraint("fixed_fee IS NULL OR fixed_fee >= 0",name="ck_delivery_rules_fee"),
        CheckConstraint("free_threshold IS NULL OR free_threshold >= 0",name="ck_delivery_rules_threshold"),
        CheckConstraint("effective_until IS NULL OR effective_until >= effective_from",name="ck_delivery_rules_dates"),
        CheckConstraint("length(currency) = 3",name="ck_delivery_rules_currency"),
    )
    organization_id: Mapped[uuid.UUID]=mapped_column(ForeignKey("organizations.id",ondelete="CASCADE"),index=True)
    rule_type: Mapped[DeliveryRuleType]=mapped_column(Enum(DeliveryRuleType,name="delivery_rule_type"))
    currency: Mapped[str]=mapped_column(String(3)); fixed_fee: Mapped[Decimal|None]=mapped_column(Numeric(18,2)); free_threshold: Mapped[Decimal|None]=mapped_column(Numeric(18,2))
    location_pattern: Mapped[str|None]=mapped_column(String(500)); postcode_pattern: Mapped[str|None]=mapped_column(String(30))
    effective_from: Mapped[date]=mapped_column(Date); effective_until: Mapped[date|None]=mapped_column(Date); priority: Mapped[int]=mapped_column(Integer,default=0); is_active: Mapped[bool]=mapped_column(Boolean,default=True)
