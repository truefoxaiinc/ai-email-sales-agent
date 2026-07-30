"""Phase 7 human-supervised sales copilot.

Revision ID: 0011_phase7_sales_copilot
Revises: 0010_phase6_knowledge_base
"""
from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0011_phase7_sales_copilot"
down_revision: str | None = "0010_phase6_knowledge_base"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def enum(name: str, *values: str) -> postgresql.ENUM:
    return postgresql.ENUM(*values, name=name, create_type=False)


def upgrade() -> None:
    session_status = enum("copilot_session_status", "ACTIVE", "AWAITING_REVIEW", "COMPLETED", "CANCELLED", "ARCHIVED")
    run_status = enum("copilot_run_status", "PENDING", "RUNNING", "COMPLETED", "COMPLETED_WITH_WARNINGS", "FAILED", "CANCELLED")
    recommendation_status = enum("copilot_recommendation_status", "DRAFT", "PENDING_REVIEW", "ACCEPTED", "REJECTED", "SUPERSEDED", "APPLIED")
    action_status = enum("copilot_action_status", "PROPOSED", "AWAITING_CONFIRMATION", "CONFIRMED", "EXECUTED", "FAILED", "CANCELLED")
    for item in (session_status, run_status, recommendation_status, action_status):
        item.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "sales_copilot_sessions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("organization_id", sa.Uuid(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_by_user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("customer_id", sa.Uuid(), sa.ForeignKey("customers.id", ondelete="RESTRICT")),
        sa.Column("customer_contact_id", sa.Uuid(), sa.ForeignKey("customer_contacts.id", ondelete="RESTRICT")),
        sa.Column("email_thread_id", sa.Uuid(), sa.ForeignKey("email_threads.id", ondelete="RESTRICT")),
        sa.Column("sales_requirement_id", sa.Uuid(), sa.ForeignKey("sales_requirements.id", ondelete="RESTRICT")),
        sa.Column("quotation_id", sa.Uuid(), sa.ForeignKey("quotes.id", ondelete="RESTRICT")),
        sa.Column("status", session_status, nullable=False),
        sa.Column("title", sa.String(300), nullable=False),
        sa.Column("objective", sa.Text()),
        sa.Column("model", sa.String(100), nullable=False),
        sa.Column("prompt_version", sa.String(50), nullable=False),
        sa.Column("context_snapshot_json", sa.JSON(), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.Column("archived_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_copilot_sessions_org_status_updated", "sales_copilot_sessions", ["organization_id", "status", "updated_at"])
    op.create_index("ix_copilot_sessions_org_creator", "sales_copilot_sessions", ["organization_id", "created_by_user_id"])
    op.create_index("ix_sales_copilot_sessions_organization_id", "sales_copilot_sessions", ["organization_id"])

    op.create_table(
        "sales_copilot_runs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("organization_id", sa.Uuid(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("session_id", sa.Uuid(), sa.ForeignKey("sales_copilot_sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("run_type", sa.String(50), nullable=False),
        sa.Column("request_fingerprint", sa.String(64), nullable=False),
        sa.Column("status", run_status, nullable=False),
        sa.Column("requested_by_user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("model", sa.String(100), nullable=False),
        sa.Column("prompt_version", sa.String(50), nullable=False),
        sa.Column("input_summary_json", sa.JSON(), nullable=False),
        sa.Column("structured_output_json", sa.JSON(), nullable=False),
        sa.Column("validation_result_json", sa.JSON(), nullable=False),
        sa.Column("evidence_json", sa.JSON(), nullable=False),
        sa.Column("token_usage_json", sa.JSON(), nullable=False),
        sa.Column("latency_ms", sa.Integer()),
        sa.Column("error_code", sa.String(100)),
        sa.Column("error_message_safe", sa.String(500)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("organization_id", "session_id", "run_type", "request_fingerprint", name="uq_copilot_run_fingerprint"),
    )
    op.create_index("ix_copilot_runs_org_session_created", "sales_copilot_runs", ["organization_id", "session_id", "created_at"])
    op.create_index("ix_copilot_runs_org_type_status", "sales_copilot_runs", ["organization_id", "run_type", "status"])
    op.create_index("ix_sales_copilot_runs_organization_id", "sales_copilot_runs", ["organization_id"])
    op.create_index("ix_sales_copilot_runs_session_id", "sales_copilot_runs", ["session_id"])

    op.create_table(
        "sales_copilot_recommendations",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("organization_id", sa.Uuid(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("session_id", sa.Uuid(), sa.ForeignKey("sales_copilot_sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("run_id", sa.Uuid(), sa.ForeignKey("sales_copilot_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("recommendation_type", sa.String(50), nullable=False),
        sa.Column("status", recommendation_status, nullable=False),
        sa.Column("title", sa.String(300), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("confidence_label", sa.String(30), nullable=False),
        sa.Column("assumptions_json", sa.JSON(), nullable=False),
        sa.Column("warnings_json", sa.JSON(), nullable=False),
        sa.Column("missing_information_json", sa.JSON(), nullable=False),
        sa.Column("evidence_json", sa.JSON(), nullable=False),
        sa.Column("reviewed_by_user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT")),
        sa.Column("reviewed_at", sa.DateTime(timezone=True)),
        sa.Column("rejection_reason", sa.String(500)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_copilot_recommendations_org_session_status", "sales_copilot_recommendations", ["organization_id", "session_id", "status"])
    op.create_index("ix_sales_copilot_recommendations_organization_id", "sales_copilot_recommendations", ["organization_id"])
    op.create_index("ix_sales_copilot_recommendations_session_id", "sales_copilot_recommendations", ["session_id"])

    op.create_table(
        "sales_copilot_actions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("organization_id", sa.Uuid(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("session_id", sa.Uuid(), sa.ForeignKey("sales_copilot_sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("recommendation_id", sa.Uuid(), sa.ForeignKey("sales_copilot_recommendations.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("action_type", sa.String(50), nullable=False),
        sa.Column("status", action_status, nullable=False),
        sa.Column("requested_by_user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("confirmed_by_user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT")),
        sa.Column("target_resource_type", sa.String(50)),
        sa.Column("target_resource_id", sa.Uuid()),
        sa.Column("request_payload_json", sa.JSON(), nullable=False),
        sa.Column("result_payload_json", sa.JSON(), nullable=False),
        sa.Column("idempotency_key", sa.String(100), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("confirmed_at", sa.DateTime(timezone=True)),
        sa.Column("executed_at", sa.DateTime(timezone=True)),
        sa.Column("failed_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("organization_id", "idempotency_key", name="uq_copilot_action_org_idempotency"),
    )
    op.create_index("ix_copilot_actions_org_session_status", "sales_copilot_actions", ["organization_id", "session_id", "status"])
    op.create_index("ix_sales_copilot_actions_organization_id", "sales_copilot_actions", ["organization_id"])


def downgrade() -> None:
    op.drop_table("sales_copilot_actions")
    op.drop_table("sales_copilot_recommendations")
    op.drop_table("sales_copilot_runs")
    op.drop_table("sales_copilot_sessions")
    for name in ("copilot_action_status", "copilot_recommendation_status", "copilot_run_status", "copilot_session_status"):
        postgresql.ENUM(name=name).drop(op.get_bind(), checkfirst=True)
