import enum
import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, Index, Integer, JSON, String, Text, UniqueConstraint, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.base import TimestampMixin, UUIDPrimaryKeyMixin


class CopilotSessionStatus(str, enum.Enum):
    ACTIVE = "active"
    AWAITING_REVIEW = "awaiting_review"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    ARCHIVED = "archived"


class CopilotRunStatus(str, enum.Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    COMPLETED_WITH_WARNINGS = "completed_with_warnings"
    FAILED = "failed"
    CANCELLED = "cancelled"


class CopilotRecommendationStatus(str, enum.Enum):
    DRAFT = "draft"
    PENDING_REVIEW = "pending_review"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    SUPERSEDED = "superseded"
    APPLIED = "applied"


class CopilotActionStatus(str, enum.Enum):
    PROPOSED = "proposed"
    AWAITING_CONFIRMATION = "awaiting_confirmation"
    CONFIRMED = "confirmed"
    EXECUTED = "executed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class SalesCopilotSession(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "sales_copilot_sessions"
    __table_args__ = (
        Index("ix_copilot_sessions_org_status_updated", "organization_id", "status", "updated_at"),
        Index("ix_copilot_sessions_org_creator", "organization_id", "created_by_user_id"),
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    created_by_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    customer_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("customers.id", ondelete="RESTRICT"))
    customer_contact_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("customer_contacts.id", ondelete="RESTRICT"))
    email_thread_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("email_threads.id", ondelete="RESTRICT"))
    sales_requirement_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("sales_requirements.id", ondelete="RESTRICT"))
    quotation_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("quotes.id", ondelete="RESTRICT"))
    status: Mapped[CopilotSessionStatus] = mapped_column(Enum(CopilotSessionStatus, name="copilot_session_status"), default=CopilotSessionStatus.ACTIVE)
    title: Mapped[str] = mapped_column(String(300))
    objective: Mapped[str | None] = mapped_column(Text)
    model: Mapped[str] = mapped_column(String(100), default="advisory")
    prompt_version: Mapped[str] = mapped_column(String(50), default="phase7-v1")
    context_snapshot_json: Mapped[dict] = mapped_column(JSON, default=dict)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class SalesCopilotRun(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "sales_copilot_runs"
    __table_args__ = (
        Index("ix_copilot_runs_org_session_created", "organization_id", "session_id", "created_at"),
        Index("ix_copilot_runs_org_type_status", "organization_id", "run_type", "status"),
        UniqueConstraint("organization_id", "session_id", "run_type", "request_fingerprint", name="uq_copilot_run_fingerprint"),
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    session_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("sales_copilot_sessions.id", ondelete="CASCADE"), index=True)
    run_type: Mapped[str] = mapped_column(String(50))
    request_fingerprint: Mapped[str] = mapped_column(String(64))
    status: Mapped[CopilotRunStatus] = mapped_column(Enum(CopilotRunStatus, name="copilot_run_status"))
    requested_by_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    model: Mapped[str] = mapped_column(String(100))
    prompt_version: Mapped[str] = mapped_column(String(50))
    input_summary_json: Mapped[dict] = mapped_column(JSON, default=dict)
    structured_output_json: Mapped[dict] = mapped_column(JSON, default=dict)
    validation_result_json: Mapped[dict] = mapped_column(JSON, default=dict)
    evidence_json: Mapped[list] = mapped_column(JSON, default=list)
    token_usage_json: Mapped[dict] = mapped_column(JSON, default=dict)
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    error_code: Mapped[str | None] = mapped_column(String(100))
    error_message_safe: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class SalesCopilotRecommendation(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "sales_copilot_recommendations"
    __table_args__ = (
        Index("ix_copilot_recommendations_org_session_status", "organization_id", "session_id", "status"),
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    session_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("sales_copilot_sessions.id", ondelete="CASCADE"), index=True)
    run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("sales_copilot_runs.id", ondelete="CASCADE"))
    recommendation_type: Mapped[str] = mapped_column(String(50))
    status: Mapped[CopilotRecommendationStatus] = mapped_column(Enum(CopilotRecommendationStatus, name="copilot_recommendation_status"))
    title: Mapped[str] = mapped_column(String(300))
    summary: Mapped[str] = mapped_column(Text)
    rationale: Mapped[str] = mapped_column(Text)
    confidence_label: Mapped[str] = mapped_column(String(30))
    assumptions_json: Mapped[list] = mapped_column(JSON, default=list)
    warnings_json: Mapped[list] = mapped_column(JSON, default=list)
    missing_information_json: Mapped[list] = mapped_column(JSON, default=list)
    evidence_json: Mapped[list] = mapped_column(JSON, default=list)
    reviewed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    rejection_reason: Mapped[str | None] = mapped_column(String(500))


class SalesCopilotAction(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "sales_copilot_actions"
    __table_args__ = (
        UniqueConstraint("organization_id", "idempotency_key", name="uq_copilot_action_org_idempotency"),
        Index("ix_copilot_actions_org_session_status", "organization_id", "session_id", "status"),
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    session_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("sales_copilot_sessions.id", ondelete="CASCADE"))
    recommendation_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("sales_copilot_recommendations.id", ondelete="RESTRICT"))
    action_type: Mapped[str] = mapped_column(String(50))
    status: Mapped[CopilotActionStatus] = mapped_column(Enum(CopilotActionStatus, name="copilot_action_status"))
    requested_by_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    confirmed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    target_resource_type: Mapped[str | None] = mapped_column(String(50))
    target_resource_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True))
    request_payload_json: Mapped[dict] = mapped_column(JSON, default=dict)
    result_payload_json: Mapped[dict] = mapped_column(JSON, default=dict)
    idempotency_key: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    executed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    failed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
