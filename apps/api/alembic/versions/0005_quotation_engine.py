"""Deterministic quotation engine.

Revision ID: 0005_quotation_engine
Revises: 0004_sales_requirements
"""
from collections.abc import Sequence
import sqlalchemy as sa
from alembic import op
revision="0005_quotation_engine"; down_revision="0004_sales_requirements"
branch_labels: str|Sequence[str]|None=None; depends_on: str|Sequence[str]|None=None
quote_status=sa.Enum("DRAFT","AWAITING_APPROVAL","APPROVED","REJECTED","SUPERSEDED","EXPIRED","SENT","CANCELLED",name="quote_status")
discount=sa.Enum("PERCENTAGE","FIXED_AMOUNT",name="quote_discount_type")
item_discount=sa.Enum("PERCENTAGE","FIXED_AMOUNT",name="quote_item_discount_type")
def upgrade():
    op.add_column("products",sa.Column("is_taxable",sa.Boolean(),server_default=sa.true(),nullable=False))
    op.add_column("customers",sa.Column("is_tax_exempt",sa.Boolean(),server_default=sa.false(),nullable=False))
    op.add_column("customers",sa.Column("tax_exemption_evidence",sa.String(500)))
    op.create_table("quote_counters",sa.Column("organization_id",sa.Uuid(),nullable=False),sa.Column("year",sa.Integer(),nullable=False),sa.Column("next_value",sa.Integer(),nullable=False),sa.ForeignKeyConstraint(["organization_id"],["organizations.id"],ondelete="CASCADE"),sa.PrimaryKeyConstraint("organization_id","year"))
    op.create_table("quotes",
      sa.Column("id",sa.Uuid(),nullable=False),sa.Column("organization_id",sa.Uuid(),nullable=False),sa.Column("sales_requirement_id",sa.Uuid(),nullable=False),
      sa.Column("customer_id",sa.Uuid()),sa.Column("customer_contact_id",sa.Uuid()),sa.Column("email_thread_id",sa.Uuid(),nullable=False),
      sa.Column("quote_number",sa.String(30),nullable=False),sa.Column("version_number",sa.Integer(),nullable=False),sa.Column("status",quote_status,nullable=False),
      sa.Column("currency",sa.String(3),nullable=False),sa.Column("issue_date",sa.Date(),nullable=False),sa.Column("valid_until",sa.Date(),nullable=False),
      *[sa.Column(n,sa.Numeric(18,2),nullable=False) for n in ("subtotal","item_discount_total","order_discount_total","delivery_total","tax_total","grand_total")],
      sa.Column("order_discount_type",discount),sa.Column("order_discount_value",sa.Numeric(18,4)),sa.Column("manual_delivery_charge",sa.Numeric(18,2)),
      sa.Column("manual_delivery_reason",sa.String(500)),sa.Column("tax_rate",sa.Numeric(7,4),nullable=False),
      sa.Column("delivery_method",sa.String(30),nullable=False),sa.Column("delivery_location",sa.String(500)),sa.Column("delivery_postcode",sa.String(30)),
      *[sa.Column(n,sa.Text()) for n in ("payment_terms","delivery_terms","warranty_terms","internal_notes","customer_notes")],
      sa.Column("calculation_snapshot",sa.JSON(),nullable=False),sa.Column("submitted_snapshot",sa.JSON()),
      *[sa.Column(n,sa.Uuid()) for n in ("created_by_user_id","submitted_by_user_id","approved_by_user_id","rejected_by_user_id")],
      sa.Column("approved_at",sa.DateTime(timezone=True)),sa.Column("rejected_at",sa.DateTime(timezone=True)),sa.Column("rejection_reason",sa.String(500)),sa.Column("sent_at",sa.DateTime(timezone=True)),
      sa.Column("email_draft_id",sa.Uuid()),sa.Column("created_at",sa.DateTime(timezone=True),server_default=sa.func.now(),nullable=False),sa.Column("updated_at",sa.DateTime(timezone=True),server_default=sa.func.now(),nullable=False),
      sa.ForeignKeyConstraint(["organization_id"],["organizations.id"],ondelete="RESTRICT"),sa.ForeignKeyConstraint(["sales_requirement_id"],["sales_requirements.id"],ondelete="RESTRICT"),
      sa.ForeignKeyConstraint(["customer_id"],["customers.id"],ondelete="RESTRICT"),sa.ForeignKeyConstraint(["customer_contact_id"],["customer_contacts.id"],ondelete="RESTRICT"),
      sa.ForeignKeyConstraint(["email_thread_id"],["email_threads.id"],ondelete="RESTRICT"),sa.ForeignKeyConstraint(["created_by_user_id"],["users.id"],ondelete="RESTRICT"),
      sa.ForeignKeyConstraint(["submitted_by_user_id"],["users.id"],ondelete="RESTRICT"),sa.ForeignKeyConstraint(["approved_by_user_id"],["users.id"],ondelete="RESTRICT"),
      sa.ForeignKeyConstraint(["rejected_by_user_id"],["users.id"],ondelete="RESTRICT"),sa.ForeignKeyConstraint(["email_draft_id"],["ai_reply_drafts.id"],ondelete="SET NULL"),
      sa.PrimaryKeyConstraint("id"),sa.UniqueConstraint("organization_id","quote_number",name="uq_quote_org_number"),sa.UniqueConstraint("organization_id","quote_number","version_number",name="uq_quote_org_lineage_version"),sa.CheckConstraint("valid_until >= issue_date",name="ck_quote_dates"))
    op.create_index("ix_quotes_organization_id","quotes",["organization_id"]);op.create_index("ix_quotes_sales_requirement_id","quotes",["sales_requirement_id"]);op.create_index("ix_quotes_status","quotes",["status"]);op.create_index("ix_quotes_org_status","quotes",["organization_id","status"])
    op.create_table("quote_items",
      sa.Column("id",sa.Uuid(),nullable=False),sa.Column("organization_id",sa.Uuid(),nullable=False),sa.Column("quote_id",sa.Uuid(),nullable=False),sa.Column("product_id",sa.Uuid()),
      sa.Column("sku_snapshot",sa.String(50)),sa.Column("name_snapshot",sa.String(300),nullable=False),sa.Column("description_snapshot",sa.Text()),sa.Column("quantity",sa.Numeric(18,4),nullable=False),
      sa.Column("unit",sa.String(50),nullable=False),sa.Column("currency",sa.String(3),nullable=False),sa.Column("unit_price",sa.Numeric(18,4),nullable=False),
      sa.Column("manual_unit_price",sa.Numeric(18,4)),sa.Column("manual_price_reason",sa.String(500)),sa.Column("price_source_id",sa.Uuid()),
      sa.Column("discount_type",item_discount),sa.Column("discount_value",sa.Numeric(18,4)),
      sa.Column("manual_discount_reason",sa.String(500)),
      *[sa.Column(n,sa.Numeric(18,2),nullable=False) for n in ("discount_amount","taxable_amount","tax_amount","line_subtotal","line_total")],
      sa.Column("tax_rate",sa.Numeric(7,4),nullable=False),sa.Column("sort_order",sa.Integer(),nullable=False),
      sa.Column("created_at",sa.DateTime(timezone=True),server_default=sa.func.now(),nullable=False),sa.Column("updated_at",sa.DateTime(timezone=True),server_default=sa.func.now(),nullable=False),
      sa.ForeignKeyConstraint(["organization_id"],["organizations.id"],ondelete="RESTRICT"),sa.ForeignKeyConstraint(["quote_id"],["quotes.id"],ondelete="RESTRICT"),sa.ForeignKeyConstraint(["product_id"],["products.id"],ondelete="RESTRICT"),
      sa.PrimaryKeyConstraint("id"),sa.CheckConstraint("quantity > 0",name="ck_quote_item_quantity"))
    op.create_index("ix_quote_items_organization_id","quote_items",["organization_id"]);op.create_index("ix_quote_items_quote_id","quote_items",["quote_id"]);op.create_index("ix_quote_items_org_quote","quote_items",["organization_id","quote_id"])
    op.create_table("quote_versions",sa.Column("id",sa.Uuid(),nullable=False),sa.Column("organization_id",sa.Uuid(),nullable=False),sa.Column("quote_id",sa.Uuid(),nullable=False),sa.Column("version_number",sa.Integer(),nullable=False),sa.Column("snapshot",sa.JSON(),nullable=False),sa.Column("change_summary",sa.String(500)),sa.Column("created_by_user_id",sa.Uuid(),nullable=False),sa.Column("created_at",sa.DateTime(timezone=True),nullable=False),sa.ForeignKeyConstraint(["organization_id"],["organizations.id"],ondelete="RESTRICT"),sa.ForeignKeyConstraint(["quote_id"],["quotes.id"],ondelete="RESTRICT"),sa.ForeignKeyConstraint(["created_by_user_id"],["users.id"],ondelete="RESTRICT"),sa.PrimaryKeyConstraint("id"),sa.UniqueConstraint("quote_id","version_number",name="uq_quote_version"))
    op.create_index("ix_quote_versions_organization_id","quote_versions",["organization_id"]);op.create_index("ix_quote_versions_quote_id","quote_versions",["quote_id"]);op.create_index("ix_quote_versions_org_quote","quote_versions",["organization_id","quote_id"])
    op.create_table("quote_documents",sa.Column("id",sa.Uuid(),nullable=False),sa.Column("organization_id",sa.Uuid(),nullable=False),sa.Column("quote_id",sa.Uuid(),nullable=False),sa.Column("document_type",sa.String(30),nullable=False),sa.Column("file_name",sa.String(255),nullable=False),sa.Column("storage_path",sa.String(2048),nullable=False),sa.Column("file_hash",sa.String(64),nullable=False),sa.Column("file_size",sa.Integer(),nullable=False),sa.Column("generated_by_user_id",sa.Uuid(),nullable=False),sa.Column("generated_at",sa.DateTime(timezone=True),nullable=False),sa.Column("is_final",sa.Boolean(),nullable=False),sa.ForeignKeyConstraint(["organization_id"],["organizations.id"],ondelete="RESTRICT"),sa.ForeignKeyConstraint(["quote_id"],["quotes.id"],ondelete="RESTRICT"),sa.ForeignKeyConstraint(["generated_by_user_id"],["users.id"],ondelete="RESTRICT"),sa.PrimaryKeyConstraint("id"),sa.UniqueConstraint("quote_id","document_type","is_final",name="uq_quote_final_document"))
    op.create_index("ix_quote_documents_organization_id","quote_documents",["organization_id"]);op.create_index("ix_quote_documents_quote_id","quote_documents",["quote_id"]);op.create_index("ix_quote_documents_org_quote","quote_documents",["organization_id","quote_id"])
    rule_discount=sa.Enum("PERCENTAGE","FIXED_AMOUNT",name="pricing_rule_discount_type")
    customer_discount=sa.Enum("PERCENTAGE","FIXED_AMOUNT",name="customer_rule_discount_type")
    order_discount=sa.Enum("PERCENTAGE","FIXED_AMOUNT",name="order_rule_discount_type")
    delivery_type=sa.Enum("FIXED","FREE_THRESHOLD","LOCATION","POSTCODE","PICKUP","NO_DELIVERY",name="delivery_rule_type")
    def common(name,*columns):
        op.create_table(name,sa.Column("id",sa.Uuid(),nullable=False),sa.Column("organization_id",sa.Uuid(),nullable=False),*columns,
          sa.Column("created_at",sa.DateTime(timezone=True),server_default=sa.func.now(),nullable=False),sa.Column("updated_at",sa.DateTime(timezone=True),server_default=sa.func.now(),nullable=False),
          sa.ForeignKeyConstraint(["organization_id"],["organizations.id"],ondelete="CASCADE"),sa.PrimaryKeyConstraint("id"))
        op.create_index(f"ix_{name}_organization_id",name,["organization_id"])
    common("customer_prices",sa.Column("customer_id",sa.Uuid(),nullable=False),sa.Column("product_id",sa.Uuid(),nullable=False),sa.Column("currency",sa.String(3),nullable=False),sa.Column("unit_price",sa.Numeric(18,4),nullable=False),sa.Column("minimum_quantity",sa.Numeric(18,4),nullable=False),sa.Column("effective_from",sa.Date(),nullable=False),sa.Column("effective_until",sa.Date()),sa.Column("is_active",sa.Boolean(),nullable=False),sa.ForeignKeyConstraint(["customer_id"],["customers.id"],ondelete="CASCADE"),sa.ForeignKeyConstraint(["product_id"],["products.id"],ondelete="CASCADE"),sa.CheckConstraint("unit_price >= 0 AND minimum_quantity > 0 AND (effective_until IS NULL OR effective_until >= effective_from)",name="ck_customer_price_values"))
    op.create_index("ix_customer_prices_lookup","customer_prices",["organization_id","customer_id","product_id","currency"])
    common("quantity_discount_rules",sa.Column("product_id",sa.Uuid()),sa.Column("product_category",sa.String(100)),sa.Column("minimum_quantity",sa.Numeric(18,4),nullable=False),sa.Column("maximum_quantity",sa.Numeric(18,4)),sa.Column("discount_type",rule_discount,nullable=False),sa.Column("discount_value",sa.Numeric(18,4),nullable=False),sa.Column("effective_from",sa.Date(),nullable=False),sa.Column("effective_until",sa.Date()),sa.Column("priority",sa.Integer(),nullable=False),sa.Column("is_active",sa.Boolean(),nullable=False),sa.ForeignKeyConstraint(["product_id"],["products.id"],ondelete="CASCADE"),sa.CheckConstraint("minimum_quantity > 0 AND (maximum_quantity IS NULL OR maximum_quantity >= minimum_quantity) AND discount_value >= 0",name="ck_quantity_discount_values"))
    common("customer_discount_rules",sa.Column("customer_id",sa.Uuid(),nullable=False),sa.Column("product_id",sa.Uuid()),sa.Column("product_category",sa.String(100)),sa.Column("discount_type",customer_discount,nullable=False),sa.Column("discount_value",sa.Numeric(18,4),nullable=False),sa.Column("maximum_discount",sa.Numeric(18,4)),sa.Column("effective_from",sa.Date(),nullable=False),sa.Column("effective_until",sa.Date()),sa.Column("priority",sa.Integer(),nullable=False),sa.Column("is_active",sa.Boolean(),nullable=False),sa.ForeignKeyConstraint(["customer_id"],["customers.id"],ondelete="CASCADE"),sa.ForeignKeyConstraint(["product_id"],["products.id"],ondelete="CASCADE"))
    common("order_discount_rules",sa.Column("minimum_subtotal",sa.Numeric(18,2),nullable=False),sa.Column("discount_type",order_discount,nullable=False),sa.Column("discount_value",sa.Numeric(18,4),nullable=False),sa.Column("currency",sa.String(3),nullable=False),sa.Column("effective_from",sa.Date(),nullable=False),sa.Column("effective_until",sa.Date()),sa.Column("priority",sa.Integer(),nullable=False),sa.Column("is_active",sa.Boolean(),nullable=False))
    common("tax_rules",sa.Column("jurisdiction_label",sa.String(200),nullable=False),sa.Column("rate",sa.Numeric(7,4),nullable=False),sa.Column("product_category",sa.String(100)),sa.Column("delivery_taxable",sa.Boolean(),nullable=False),sa.Column("effective_from",sa.Date(),nullable=False),sa.Column("effective_until",sa.Date()),sa.Column("priority",sa.Integer(),nullable=False),sa.Column("is_active",sa.Boolean(),nullable=False),sa.CheckConstraint("rate >= 0 AND rate <= 100",name="ck_tax_rule_rate"))
    common("delivery_rules",sa.Column("rule_type",delivery_type,nullable=False),sa.Column("currency",sa.String(3),nullable=False),sa.Column("fixed_fee",sa.Numeric(18,2)),sa.Column("free_threshold",sa.Numeric(18,2)),sa.Column("location_pattern",sa.String(500)),sa.Column("postcode_pattern",sa.String(30)),sa.Column("effective_from",sa.Date(),nullable=False),sa.Column("effective_until",sa.Date()),sa.Column("priority",sa.Integer(),nullable=False),sa.Column("is_active",sa.Boolean(),nullable=False))
    op.add_column("ai_reply_drafts",sa.Column("quote_document_id",sa.Uuid()))
    op.create_foreign_key("fk_ai_reply_quote_document","ai_reply_drafts","quote_documents",["quote_document_id"],["id"],ondelete="SET NULL")
def downgrade():
    op.drop_constraint("fk_ai_reply_quote_document","ai_reply_drafts",type_="foreignkey");op.drop_column("ai_reply_drafts","quote_document_id")
    for table in ("delivery_rules","tax_rules","order_discount_rules","customer_discount_rules","quantity_discount_rules","customer_prices"): op.drop_table(table)
    op.drop_table("quote_documents");op.drop_table("quote_versions");op.drop_table("quote_items");op.drop_table("quotes");op.drop_table("quote_counters")
    op.drop_column("customers","tax_exemption_evidence");op.drop_column("customers","is_tax_exempt");op.drop_column("products","is_taxable")
    item_discount.drop(op.get_bind(),checkfirst=True);discount.drop(op.get_bind(),checkfirst=True);quote_status.drop(op.get_bind(),checkfirst=True)
