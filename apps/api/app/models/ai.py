import enum
import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import Boolean, DateTime, Enum, Float, ForeignKey, Index, Integer, JSON, Numeric, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.base import TimestampMixin, UUIDPrimaryKeyMixin


class EmailCategory(str, enum.Enum):
    SALES_ENQUIRY = "sales_enquiry"
    QUOTATION_REQUEST = "quotation_request"
    PRODUCT_ENQUIRY = "product_enquiry"
    SERVICE_ENQUIRY = "service_enquiry"
    PRICING_ENQUIRY = "pricing_enquiry"
    BULK_ORDER_ENQUIRY = "bulk_order_enquiry"
    RENEWAL_ENQUIRY = "renewal_enquiry"
    CUSTOMER_SUPPORT = "customer_support"
    ORDER_STATUS = "order_status"
    COMPLAINT = "complaint"
    PAYMENT_RELATED = "payment_related"
    MEETING_REQUEST = "meeting_request"
    PARTNERSHIP = "partnership"
    VENDOR_EMAIL = "vendor_email"
    JOB_APPLICATION = "job_application"
    SPAM = "spam"
    GENERAL_BUSINESS = "general_business"
    UNKNOWN = "unknown"


class Urgency(str, enum.Enum):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    CRITICAL = "critical"


class Sentiment(str, enum.Enum):
    POSITIVE = "positive"
    NEUTRAL = "neutral"
    NEGATIVE = "negative"
    MIXED = "mixed"


class ProcessingStatus(str, enum.Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


class ApprovalStatus(str, enum.Enum):
    PENDING_REVIEW = "pending_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    EDITED = "edited"
    SENT = "sent"


class GenerationStatus(str, enum.Enum):
    PENDING = "pending"
    COMPLETED = "completed"
    FAILED = "failed"


class ReplyTone(str, enum.Enum):
    PROFESSIONAL = "professional"
    FRIENDLY = "friendly"
    CONCISE = "concise"
    FORMAL = "formal"
    APOLOGETIC = "apologetic"
    PERSUASIVE = "persuasive"


class EmailAnalysis(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "email_analyses"
    __table_args__ = (
        Index("ix_email_analyses_org_thread", "organization_id", "thread_id"),
        Index("ix_email_analyses_org_category", "organization_id", "category"),
        Index("ix_email_analyses_org_status", "organization_id", "processing_status"),
        Index(
            "uq_email_analysis_completed_version",
            "email_message_id",
            "prompt_version",
            unique=True,
            postgresql_where=text("processing_status = 'COMPLETED'"),
            sqlite_where=text("processing_status = 'COMPLETED'"),
        ),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    email_account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("email_accounts.id", ondelete="CASCADE"))
    thread_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("email_threads.id", ondelete="CASCADE"))
    email_message_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("email_messages.id", ondelete="CASCADE"), index=True)
    category: Mapped[EmailCategory | None] = mapped_column(Enum(EmailCategory, name="email_category"))
    confidence: Mapped[float | None] = mapped_column(Float)
    urgency: Mapped[Urgency | None] = mapped_column(Enum(Urgency, name="email_urgency"))
    sentiment: Mapped[Sentiment | None] = mapped_column(Enum(Sentiment, name="email_sentiment"))
    language: Mapped[str | None] = mapped_column(String(50))
    requires_reply: Mapped[bool | None] = mapped_column(Boolean)
    requires_human_review: Mapped[bool | None] = mapped_column(Boolean)
    summary: Mapped[str | None] = mapped_column(Text)
    requested_actions: Mapped[list[str]] = mapped_column(JSON, default=list)
    detected_customer_name: Mapped[str | None] = mapped_column(String(320))
    detected_customer_email: Mapped[str | None] = mapped_column(String(320))
    detected_customer_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("customers.id", ondelete="SET NULL"))
    sales_probability: Mapped[float | None] = mapped_column(Float)
    reasoning_summary: Mapped[str | None] = mapped_column(Text)
    security_warning: Mapped[str | None] = mapped_column(Text)
    model_provider: Mapped[str] = mapped_column(String(50))
    model_name: Mapped[str] = mapped_column(String(100))
    prompt_version: Mapped[str] = mapped_column(String(50))
    processing_status: Mapped[ProcessingStatus] = mapped_column(Enum(ProcessingStatus, name="analysis_processing_status"), index=True)
    error_message: Mapped[str | None] = mapped_column(String(500))
    analyzed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AIReplyDraft(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "ai_reply_drafts"
    __table_args__ = (
        Index("ix_ai_reply_drafts_org_thread", "organization_id", "thread_id"),
        Index("ix_ai_reply_drafts_org_approval", "organization_id", "approval_status"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    email_account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("email_accounts.id", ondelete="CASCADE"))
    thread_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("email_threads.id", ondelete="CASCADE"), index=True)
    reply_to_message_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("email_messages.id", ondelete="RESTRICT"))
    email_analysis_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("email_analyses.id", ondelete="RESTRICT"))
    recipient_emails: Mapped[list[str]] = mapped_column(JSON, default=list)
    cc_emails: Mapped[list[str]] = mapped_column(JSON, default=list)
    subject: Mapped[str] = mapped_column(String(998))
    text_body: Mapped[str] = mapped_column(Text)
    html_body: Mapped[str] = mapped_column(Text)
    tone: Mapped[ReplyTone] = mapped_column(Enum(ReplyTone, name="ai_reply_tone"))
    language: Mapped[str] = mapped_column(String(50))
    model_provider: Mapped[str] = mapped_column(String(50))
    model_name: Mapped[str] = mapped_column(String(100))
    prompt_version: Mapped[str] = mapped_column(String(50))
    generation_status: Mapped[GenerationStatus] = mapped_column(Enum(GenerationStatus, name="ai_generation_status"))
    approval_status: Mapped[ApprovalStatus] = mapped_column(Enum(ApprovalStatus, name="ai_approval_status"), index=True)
    generated_by_ai: Mapped[bool] = mapped_column(Boolean, default=True)
    reviewed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    approved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    rejection_reason: Mapped[str | None] = mapped_column(String(500))
    gmail_response_id: Mapped[str | None] = mapped_column(String(255))
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error_message: Mapped[str | None] = mapped_column(String(500))
    quote_document_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("quote_documents.id", ondelete="SET NULL", use_alter=True, name="fk_ai_reply_quote_document"))


class AIUsageRecord(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "ai_usage_records"
    __table_args__ = (Index("ix_ai_usage_org_created", "organization_id", "created_at"),)

    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    operation: Mapped[str] = mapped_column(String(50))
    provider: Mapped[str] = mapped_column(String(50))
    model: Mapped[str] = mapped_column(String(100))
    input_tokens: Mapped[int | None] = mapped_column(Integer)
    output_tokens: Mapped[int | None] = mapped_column(Integer)
    estimated_cost: Mapped[Decimal | None] = mapped_column(Numeric(14, 6))
    success: Mapped[bool] = mapped_column(Boolean)
    error_type: Mapped[str | None] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("CURRENT_TIMESTAMP"))
