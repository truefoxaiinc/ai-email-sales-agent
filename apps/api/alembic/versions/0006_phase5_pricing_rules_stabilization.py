"""Phase 5 pricing-rule schema stabilization.

Revision ID: 0006_phase5_stabilization
Revises: 0005_quotation_engine
"""
from collections.abc import Sequence
from alembic import op
import sqlalchemy as sa
revision="0006_phase5_stabilization";down_revision="0005_quotation_engine"
branch_labels: str|Sequence[str]|None=None;depends_on: str|Sequence[str]|None=None
def upgrade():
    op.create_index("ix_customer_discount_rules_customer_id","customer_discount_rules",["customer_id"])
    op.create_index("ix_customer_prices_customer_id","customer_prices",["customer_id"])
    op.create_index("ix_customer_prices_product_id","customer_prices",["product_id"])
    op.alter_column("quotes","created_by_user_id",existing_type=sa.Uuid(),nullable=False)
    op.add_column("quotes",sa.Column("manual_order_discount_reason",sa.String(length=500),nullable=True))
    op.add_column("quote_items",sa.Column("price_source",sa.String(length=50),nullable=True))
    op.add_column("quote_documents",sa.Column("version_number",sa.Integer(),nullable=True))
    op.execute("UPDATE quote_documents SET version_number = quotes.version_number FROM quotes WHERE quote_documents.quote_id = quotes.id")
    op.alter_column("quote_documents","version_number",existing_type=sa.Integer(),nullable=False)
    op.drop_constraint("uq_quote_final_document","quote_documents",type_="unique")
    op.create_unique_constraint("uq_quote_final_document_version","quote_documents",["quote_id","version_number","document_type","is_final"])
def downgrade():
    op.drop_constraint("uq_quote_final_document_version","quote_documents",type_="unique")
    op.create_unique_constraint("uq_quote_final_document","quote_documents",["quote_id","document_type","is_final"])
    op.drop_column("quote_documents","version_number")
    op.drop_column("quote_items","price_source")
    op.drop_column("quotes","manual_order_discount_reason")
    op.alter_column("quotes","created_by_user_id",existing_type=sa.Uuid(),nullable=True)
    op.drop_index("ix_customer_prices_product_id",table_name="customer_prices")
    op.drop_index("ix_customer_prices_customer_id",table_name="customer_prices")
    op.drop_index("ix_customer_discount_rules_customer_id",table_name="customer_discount_rules")
