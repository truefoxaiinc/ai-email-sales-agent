"""AI email analysis and reply drafts.

Revision ID: 0003_ai_analysis
Revises: 0002_gmail_inbox
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_ai_analysis"
down_revision: str | None = "0002_gmail_inbox"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

category = sa.Enum("SALES_ENQUIRY", "QUOTATION_REQUEST", "CUSTOMER_SUPPORT", "ORDER_STATUS", "COMPLAINT", "PAYMENT_RELATED", "MEETING_REQUEST", "PARTNERSHIP", "VENDOR_EMAIL", "JOB_APPLICATION", "SPAM", "GENERAL_BUSINESS", "UNKNOWN", name="email_category")
urgency = sa.Enum("LOW", "NORMAL", "HIGH", "CRITICAL", name="email_urgency")
sentiment = sa.Enum("POSITIVE", "NEUTRAL", "NEGATIVE", "MIXED", name="email_sentiment")
processing = sa.Enum("PENDING", "PROCESSING", "COMPLETED", "FAILED", "SKIPPED", name="analysis_processing_status")
tone = sa.Enum("PROFESSIONAL", "FRIENDLY", "CONCISE", "FORMAL", "APOLOGETIC", "PERSUASIVE", name="ai_reply_tone")
generation = sa.Enum("PENDING", "COMPLETED", "FAILED", name="ai_generation_status")
approval = sa.Enum("PENDING_REVIEW", "APPROVED", "REJECTED", "EDITED", "SENT", name="ai_approval_status")


def timestamps() -> list[sa.Column]:
    return [
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    ]


def upgrade() -> None:
    op.create_table(
        "email_analyses",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("email_account_id", sa.Uuid(), nullable=False),
        sa.Column("thread_id", sa.Uuid(), nullable=False),
        sa.Column("email_message_id", sa.Uuid(), nullable=False),
        sa.Column("category", category),
        sa.Column("confidence", sa.Float()),
        sa.Column("urgency", urgency),
        sa.Column("sentiment", sentiment),
        sa.Column("language", sa.String(50)),
        sa.Column("requires_reply", sa.Boolean()),
        sa.Column("requires_human_review", sa.Boolean()),
        sa.Column("summary", sa.Text()),
        sa.Column("requested_actions", sa.JSON(), nullable=False),
        sa.Column("detected_customer_name", sa.String(320)),
        sa.Column("detected_customer_email", sa.String(320)),
        sa.Column("detected_customer_id", sa.Uuid()),
        sa.Column("sales_probability", sa.Float()),
        sa.Column("reasoning_summary", sa.Text()),
        sa.Column("security_warning", sa.Text()),
        sa.Column("model_provider", sa.String(50), nullable=False),
        sa.Column("model_name", sa.String(100), nullable=False),
        sa.Column("prompt_version", sa.String(50), nullable=False),
        sa.Column("processing_status", processing, nullable=False),
        sa.Column("error_message", sa.String(500)),
        sa.Column("analyzed_at", sa.DateTime(timezone=True)),
        *timestamps(),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["email_account_id"], ["email_accounts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["thread_id"], ["email_threads.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["email_message_id"], ["email_messages.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["detected_customer_id"], ["customers.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_email_analyses_organization_id", "email_analyses", ["organization_id"])
    op.create_index("ix_email_analyses_email_message_id", "email_analyses", ["email_message_id"])
    op.create_index("ix_email_analyses_processing_status", "email_analyses", ["processing_status"])
    op.create_index("ix_email_analyses_org_thread", "email_analyses", ["organization_id", "thread_id"])
    op.create_index("ix_email_analyses_org_category", "email_analyses", ["organization_id", "category"])
    op.create_index("ix_email_analyses_org_status", "email_analyses", ["organization_id", "processing_status"])
    op.create_index("uq_email_analysis_completed_version", "email_analyses", ["email_message_id", "prompt_version"], unique=True, postgresql_where=sa.text("processing_status = 'COMPLETED'"), sqlite_where=sa.text("processing_status = 'COMPLETED'"))

    op.create_table(
        "ai_reply_drafts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("email_account_id", sa.Uuid(), nullable=False),
        sa.Column("thread_id", sa.Uuid(), nullable=False),
        sa.Column("reply_to_message_id", sa.Uuid(), nullable=False),
        sa.Column("email_analysis_id", sa.Uuid(), nullable=False),
        sa.Column("recipient_emails", sa.JSON(), nullable=False),
        sa.Column("cc_emails", sa.JSON(), nullable=False),
        sa.Column("subject", sa.String(998), nullable=False),
        sa.Column("text_body", sa.Text(), nullable=False),
        sa.Column("html_body", sa.Text(), nullable=False),
        sa.Column("tone", tone, nullable=False),
        sa.Column("language", sa.String(50), nullable=False),
        sa.Column("model_provider", sa.String(50), nullable=False),
        sa.Column("model_name", sa.String(100), nullable=False),
        sa.Column("prompt_version", sa.String(50), nullable=False),
        sa.Column("generation_status", generation, nullable=False),
        sa.Column("approval_status", approval, nullable=False),
        sa.Column("generated_by_ai", sa.Boolean(), nullable=False),
        sa.Column("reviewed_by_user_id", sa.Uuid()),
        sa.Column("approved_by_user_id", sa.Uuid()),
        sa.Column("approved_at", sa.DateTime(timezone=True)),
        sa.Column("rejection_reason", sa.String(500)),
        sa.Column("gmail_response_id", sa.String(255)),
        sa.Column("sent_at", sa.DateTime(timezone=True)),
        sa.Column("error_message", sa.String(500)),
        *timestamps(),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["email_account_id"], ["email_accounts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["thread_id"], ["email_threads.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["reply_to_message_id"], ["email_messages.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["email_analysis_id"], ["email_analyses.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["reviewed_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["approved_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ai_reply_drafts_organization_id", "ai_reply_drafts", ["organization_id"])
    op.create_index("ix_ai_reply_drafts_thread_id", "ai_reply_drafts", ["thread_id"])
    op.create_index("ix_ai_reply_drafts_approval_status", "ai_reply_drafts", ["approval_status"])
    op.create_index("ix_ai_reply_drafts_org_thread", "ai_reply_drafts", ["organization_id", "thread_id"])
    op.create_index("ix_ai_reply_drafts_org_approval", "ai_reply_drafts", ["organization_id", "approval_status"])

    op.create_table(
        "ai_usage_records",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid()),
        sa.Column("operation", sa.String(50), nullable=False),
        sa.Column("provider", sa.String(50), nullable=False),
        sa.Column("model", sa.String(100), nullable=False),
        sa.Column("input_tokens", sa.Integer()),
        sa.Column("output_tokens", sa.Integer()),
        sa.Column("estimated_cost", sa.Numeric(14, 6)),
        sa.Column("success", sa.Boolean(), nullable=False),
        sa.Column("error_type", sa.String(100)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ai_usage_records_organization_id", "ai_usage_records", ["organization_id"])
    op.create_index("ix_ai_usage_org_created", "ai_usage_records", ["organization_id", "created_at"])


def downgrade() -> None:
    op.drop_table("ai_usage_records")
    op.drop_table("ai_reply_drafts")
    op.drop_table("email_analyses")
    approval.drop(op.get_bind(), checkfirst=True)
    generation.drop(op.get_bind(), checkfirst=True)
    tone.drop(op.get_bind(), checkfirst=True)
    processing.drop(op.get_bind(), checkfirst=True)
    sentiment.drop(op.get_bind(), checkfirst=True)
    urgency.drop(op.get_bind(), checkfirst=True)
    category.drop(op.get_bind(), checkfirst=True)
