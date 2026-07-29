"""Allow opaque Gmail attachment metadata longer than 255 characters.

Revision ID: 0008_gmail_attachment_metadata
Revises: 0007_phase5_constraints
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision = "0008_gmail_attachment_metadata"
down_revision = "0007_phase5_constraints"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.alter_column(
        "email_attachments",
        "provider_attachment_id",
        existing_type=sa.String(length=255),
        type_=sa.Text(),
        existing_nullable=False,
    )
    op.alter_column(
        "email_attachments",
        "mime_type",
        existing_type=sa.String(length=255),
        type_=sa.Text(),
        existing_nullable=False,
    )


def downgrade() -> None:
    op.alter_column(
        "email_attachments",
        "mime_type",
        existing_type=sa.Text(),
        type_=sa.String(length=255),
        existing_nullable=False,
    )
    op.alter_column(
        "email_attachments",
        "provider_attachment_id",
        existing_type=sa.Text(),
        type_=sa.String(length=255),
        existing_nullable=False,
    )
