"""Sales enquiry requirement extraction.

Revision ID: 0004_sales_requirements
Revises: 0003_ai_analysis
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004_sales_requirements"
down_revision: str | None = "0003_ai_analysis"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

enquiry_type = sa.Enum(
    "SALES_ENQUIRY", "QUOTATION_REQUEST", "PRODUCT_ENQUIRY", "SERVICE_ENQUIRY",
    "PRICING_ENQUIRY", "BULK_ORDER_ENQUIRY", "RENEWAL_ENQUIRY",
    name="sales_enquiry_type",
)
readiness = sa.Enum(
    "NOT_SALES_RELATED", "INSUFFICIENT_INFORMATION", "NEEDS_CLARIFICATION",
    "READY_FOR_PRODUCT_MATCHING", "MANUAL_REVIEW_REQUIRED",
    name="quotation_readiness",
)
status = sa.Enum("EXTRACTED", "EDITED", "REVIEWED", "REJECTED", name="sales_requirement_status")


def upgrade() -> None:
    with op.get_context().autocommit_block():
        for value in (
            "PRODUCT_ENQUIRY", "SERVICE_ENQUIRY", "PRICING_ENQUIRY",
            "BULK_ORDER_ENQUIRY", "RENEWAL_ENQUIRY",
        ):
            op.execute(sa.text(f"ALTER TYPE email_category ADD VALUE IF NOT EXISTS '{value}'"))

    op.create_table(
        "sales_requirements",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("email_thread_id", sa.Uuid(), nullable=False),
        sa.Column("email_message_id", sa.Uuid(), nullable=False),
        sa.Column("ai_analysis_id", sa.Uuid(), nullable=False),
        sa.Column("enquiry_type", enquiry_type, nullable=False),
        sa.Column("customer_name", sa.String(320)),
        sa.Column("company_name", sa.String(320)),
        sa.Column("customer_email", sa.String(320)),
        sa.Column("customer_phone", sa.String(50)),
        sa.Column("requested_items", sa.JSON(), nullable=False),
        sa.Column("service_requirements", sa.JSON(), nullable=False),
        sa.Column("delivery_location", sa.String(500)),
        sa.Column("delivery_postcode", sa.String(30)),
        sa.Column("requested_delivery_date", sa.Date()),
        sa.Column("budget_amount", sa.Numeric(18, 2)),
        sa.Column("budget_currency", sa.String(3)),
        sa.Column("payment_terms_requested", sa.String(500)),
        sa.Column("installation_required", sa.Boolean()),
        sa.Column("warranty_requested", sa.Boolean()),
        sa.Column("special_conditions", sa.JSON(), nullable=False),
        sa.Column("missing_fields", sa.JSON(), nullable=False),
        sa.Column("ambiguities", sa.JSON(), nullable=False),
        sa.Column("quotation_readiness", readiness, nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("extraction_version", sa.String(50), nullable=False),
        sa.Column("status", status, nullable=False),
        sa.Column("reviewed_by_user_id", sa.Uuid()),
        sa.Column("reviewed_at", sa.DateTime(timezone=True)),
        sa.Column("clarification_draft_id", sa.Uuid()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["email_thread_id"], ["email_threads.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["email_message_id"], ["email_messages.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["ai_analysis_id"], ["email_analyses.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["reviewed_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["clarification_draft_id"], ["ai_reply_drafts.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint("confidence >= 0 AND confidence <= 1", name="ck_sales_requirements_confidence"),
        sa.CheckConstraint(
            "budget_currency IS NULL OR budget_currency ~ '^[A-Z]{3}$'",
            name="ck_sales_requirements_currency",
        ),
    )
    for name, columns in (
        ("ix_sales_requirements_organization_id", ["organization_id"]),
        ("ix_sales_requirements_email_thread_id", ["email_thread_id"]),
        ("ix_sales_requirements_email_message_id", ["email_message_id"]),
        ("ix_sales_requirements_ai_analysis_id", ["ai_analysis_id"]),
        ("ix_sales_requirements_status", ["status"]),
        ("ix_sales_requirements_org_message", ["organization_id", "email_message_id"]),
        ("ix_sales_requirements_org_status", ["organization_id", "status"]),
        ("ix_sales_requirements_org_readiness", ["organization_id", "quotation_readiness"]),
    ):
        op.create_index(name, "sales_requirements", columns)


def downgrade() -> None:
    op.drop_table("sales_requirements")
    status.drop(op.get_bind(), checkfirst=True)
    readiness.drop(op.get_bind(), checkfirst=True)
    enquiry_type.drop(op.get_bind(), checkfirst=True)
    # PostgreSQL enum values cannot be safely removed while preserving existing data.
