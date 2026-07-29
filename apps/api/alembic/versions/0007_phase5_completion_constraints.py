"""Phase 5 completion constraints.

Revision ID: 0007_phase5_constraints
Revises: 0006_phase5_stabilization
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision = "0007_phase5_constraints"
down_revision = "0006_phase5_stabilization"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("customer_discount_rules", sa.Column("currency", sa.String(3)))
    checks = {
        "customer_prices": [
            ("ck_customer_prices_nonnegative", "unit_price >= 0"),
            ("ck_customer_prices_minimum_quantity", "minimum_quantity > 0"),
            ("ck_customer_prices_dates", "effective_until IS NULL OR effective_until >= effective_from"),
            ("ck_customer_prices_currency", "length(currency) = 3"),
        ],
        "quantity_discount_rules": [
            ("ck_quantity_rules_minimum", "minimum_quantity > 0"),
            ("ck_quantity_rules_maximum", "maximum_quantity IS NULL OR maximum_quantity >= minimum_quantity"),
            ("ck_quantity_rules_nonnegative", "discount_value >= 0"),
            ("ck_quantity_rules_dates", "effective_until IS NULL OR effective_until >= effective_from"),
        ],
        "customer_discount_rules": [
            ("ck_customer_rules_nonnegative", "discount_value >= 0"),
            ("ck_customer_rules_maximum", "maximum_discount IS NULL OR maximum_discount >= 0"),
            ("ck_customer_rules_dates", "effective_until IS NULL OR effective_until >= effective_from"),
            ("ck_customer_rules_currency", "currency IS NULL OR length(currency) = 3"),
        ],
        "order_discount_rules": [
            ("ck_order_rules_subtotal", "minimum_subtotal >= 0"),
            ("ck_order_rules_nonnegative", "discount_value >= 0"),
            ("ck_order_rules_dates", "effective_until IS NULL OR effective_until >= effective_from"),
            ("ck_order_rules_currency", "length(currency) = 3"),
        ],
        "tax_rules": [
            ("ck_tax_rules_dates", "effective_until IS NULL OR effective_until >= effective_from"),
        ],
        "delivery_rules": [
            ("ck_delivery_rules_fee", "fixed_fee IS NULL OR fixed_fee >= 0"),
            ("ck_delivery_rules_threshold", "free_threshold IS NULL OR free_threshold >= 0"),
            ("ck_delivery_rules_dates", "effective_until IS NULL OR effective_until >= effective_from"),
            ("ck_delivery_rules_currency", "length(currency) = 3"),
        ],
    }
    for table, constraints in checks.items():
        for name, expression in constraints:
            op.create_check_constraint(name, table, expression)


def downgrade() -> None:
    for table, names in {
        "delivery_rules": ["ck_delivery_rules_currency", "ck_delivery_rules_dates", "ck_delivery_rules_threshold", "ck_delivery_rules_fee"],
        "tax_rules": ["ck_tax_rules_dates"],
        "order_discount_rules": ["ck_order_rules_currency", "ck_order_rules_dates", "ck_order_rules_nonnegative", "ck_order_rules_subtotal"],
        "customer_discount_rules": ["ck_customer_rules_currency", "ck_customer_rules_dates", "ck_customer_rules_maximum", "ck_customer_rules_nonnegative"],
        "quantity_discount_rules": ["ck_quantity_rules_dates", "ck_quantity_rules_nonnegative", "ck_quantity_rules_maximum", "ck_quantity_rules_minimum"],
        "customer_prices": ["ck_customer_prices_currency", "ck_customer_prices_dates", "ck_customer_prices_minimum_quantity", "ck_customer_prices_nonnegative"],
    }.items():
        for name in names:
            op.drop_constraint(name, table, type_="check")
    op.drop_column("customer_discount_rules", "currency")
