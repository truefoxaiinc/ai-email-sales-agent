"""Add production query-path indexes.

Revision ID: 0009_production_query_indexes
Revises: 0008_gmail_attachment_metadata
"""

from collections.abc import Sequence

from alembic import op

revision = "0009_production_query_indexes"
down_revision = "0008_gmail_attachment_metadata"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index(
        "ix_email_threads_org_unread_last",
        "email_threads",
        ["organization_id", "unread", "last_message_at"],
    )
    op.create_index(
        "ix_email_messages_org_received",
        "email_messages",
        ["organization_id", "received_at"],
    )
    op.create_index(
        "ix_quotes_org_updated",
        "quotes",
        ["organization_id", "updated_at"],
    )
    op.create_index(
        "ix_quote_items_quote_sort",
        "quote_items",
        ["quote_id", "sort_order"],
    )
    op.create_index(
        "ix_audit_logs_org_created",
        "audit_logs",
        ["organization_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_audit_logs_org_created", table_name="audit_logs")
    op.drop_index("ix_quote_items_quote_sort", table_name="quote_items")
    op.drop_index("ix_quotes_org_updated", table_name="quotes")
    op.drop_index("ix_email_messages_org_received", table_name="email_messages")
    op.drop_index("ix_email_threads_org_unread_last", table_name="email_threads")
