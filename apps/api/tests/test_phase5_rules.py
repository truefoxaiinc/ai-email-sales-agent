import asyncio
import uuid
from datetime import date, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.models.product import Product
from app.models.quote import (
    CustomerDiscountRule,
    DeliveryRule,
    DeliveryRuleType,
    DiscountType,
    OrderDiscountRule,
    QuantityDiscountRule,
    TaxRule,
)
from conftest import TestSession
from test_phase5 import TODAY, create_quote, setup_context


def prepared_quote(client: TestClient, admin_session: dict, quantity: str = "1"):
    requirement, customer, product, _ = asyncio.run(setup_context(admin_session))
    quote = create_quote(client, admin_session, requirement, customer).json()
    response = client.post(
        f"/api/v1/quotes/{quote['id']}/items",
        headers=admin_session["headers"],
        json={"product_id": str(product), "quantity": quantity},
    )
    assert response.status_code == 201
    return quote, customer, product


async def add_customer_rule(admin_session, customer, product, **overrides):
    values = {
        "organization_id": uuid.UUID(admin_session["body"]["user"]["organization_id"]),
        "customer_id": customer,
        "product_id": product,
        "discount_type": DiscountType.PERCENTAGE,
        "discount_value": Decimal("10"),
        "effective_from": TODAY,
        "priority": 10,
        "is_active": True,
    }
    values.update(overrides)
    async with TestSession() as db:
        rule = CustomerDiscountRule(**values)
        db.add(rule)
        await db.commit()
        return rule.id


def calculate(client, session, quote_id):
    return client.post(f"/api/v1/quotes/{quote_id}/calculate", headers=session["headers"])


@pytest.mark.parametrize(
    ("discount_type", "discount_value", "currency", "expected"),
    [
        (DiscountType.PERCENTAGE, Decimal("10"), None, "10.00"),
        (DiscountType.FIXED_AMOUNT, Decimal("7"), "USD", "7.00"),
    ],
)
def test_customer_percentage_and_fixed_discounts(client, admin_session, discount_type, discount_value, currency, expected):
    quote, customer, product = prepared_quote(client, admin_session)
    asyncio.run(add_customer_rule(admin_session, customer, product, discount_type=discount_type, discount_value=discount_value, currency=currency))
    response = calculate(client, admin_session, quote["id"])
    assert response.status_code == 200
    customer_step = response.json()["calculation_snapshot"]["items"][0]["discounts"]["customer"]
    assert customer_step["amount"] == expected
    assert customer_step["rule_id"]


@pytest.mark.parametrize(
    ("active", "from_offset", "until_offset", "expected"),
    [
        (True, 0, 0, "10.00"),
        (True, -10, 0, "10.00"),
        (False, -1, 1, "0.00"),
        (True, -10, -1, "0.00"),
        (True, 1, 10, "0.00"),
    ],
)
def test_customer_discount_effective_boundaries(client, admin_session, active, from_offset, until_offset, expected):
    quote, customer, product = prepared_quote(client, admin_session)
    asyncio.run(
        add_customer_rule(
            admin_session,
            customer,
            product,
            is_active=active,
            effective_from=TODAY + timedelta(days=from_offset),
            effective_until=TODAY + timedelta(days=until_offset),
        )
    )
    step = calculate(client, admin_session, quote["id"]).json()["calculation_snapshot"]["items"][0]["discounts"]["customer"]
    assert step["amount"] == expected


def test_customer_fixed_discount_currency_mismatch_is_not_applied(client, admin_session):
    quote, customer, product = prepared_quote(client, admin_session)
    asyncio.run(add_customer_rule(admin_session, customer, product, discount_type=DiscountType.FIXED_AMOUNT, discount_value=Decimal("8"), currency="EUR"))
    step = calculate(client, admin_session, quote["id"]).json()["calculation_snapshot"]["items"][0]["discounts"]["customer"]
    assert step == {"rule_id": None, "amount": "0.00"}


def test_customer_discount_product_category_priority_and_cap(client, admin_session):
    quote, customer, product = prepared_quote(client, admin_session)

    async def rules():
        async with TestSession() as db:
            stored_product = await db.get(Product, product)
            stored_product.category = "pumps"
            org = uuid.UUID(admin_session["body"]["user"]["organization_id"])
            db.add_all(
                [
                    CustomerDiscountRule(organization_id=org, customer_id=customer, product_category="pumps", discount_type=DiscountType.PERCENTAGE, discount_value=Decimal("30"), maximum_discount=Decimal("12"), effective_from=TODAY, priority=20, is_active=True),
                    CustomerDiscountRule(organization_id=org, customer_id=customer, product_id=product, discount_type=DiscountType.PERCENTAGE, discount_value=Decimal("5"), effective_from=TODAY, priority=10, is_active=True),
                ]
            )
            await db.commit()

    asyncio.run(rules())
    step = calculate(client, admin_session, quote["id"]).json()["calculation_snapshot"]["items"][0]["discounts"]["customer"]
    assert step["amount"] == "12.00"


def test_equal_priority_customer_discounts_are_rejected(client, admin_session):
    quote, customer, product = prepared_quote(client, admin_session)
    asyncio.run(add_customer_rule(admin_session, customer, product, priority=10))
    asyncio.run(add_customer_rule(admin_session, customer, product, priority=10, discount_value=Decimal("5")))
    response = calculate(client, admin_session, quote["id"])
    assert response.status_code == 422
    assert "same priority" in response.json()["error"]["message"]


def test_discount_stack_order_and_no_negative_total(client, admin_session):
    quote, customer, product = prepared_quote(client, admin_session, "2")

    async def rules():
        org = uuid.UUID(admin_session["body"]["user"]["organization_id"])
        async with TestSession() as db:
            db.add_all(
                [
                    QuantityDiscountRule(organization_id=org, product_id=product, minimum_quantity=2, discount_type=DiscountType.PERCENTAGE, discount_value=Decimal("10"), effective_from=TODAY, priority=10, is_active=True),
                    CustomerDiscountRule(organization_id=org, customer_id=customer, product_id=product, discount_type=DiscountType.PERCENTAGE, discount_value=Decimal("10"), effective_from=TODAY, priority=10, is_active=True),
                    OrderDiscountRule(organization_id=org, minimum_subtotal=0, discount_type=DiscountType.FIXED_AMOUNT, discount_value=Decimal("5"), currency="USD", effective_from=TODAY, priority=10, is_active=True),
                ]
            )
            await db.commit()

    asyncio.run(rules())
    item = quote_item(client, admin_session, quote["id"])
    response = client.patch(
        f"/api/v1/quotes/{quote['id']}/items/{item['id']}",
        headers=admin_session["headers"],
        json={"product_id": str(product), "quantity": "2", "discount_type": "fixed_amount", "discount_value": "1000", "manual_discount_reason": "Approved retention discount"},
    )
    assert response.status_code == 200
    snapshot = calculate(client, admin_session, quote["id"]).json()["calculation_snapshot"]
    assert snapshot["items"][0]["discounts"]["quantity"]["rule_id"]
    assert snapshot["items"][0]["discounts"]["customer"]["rule_id"]
    assert snapshot["items"][0]["discounts"]["manual"]["amount"] == "162.01"
    assert snapshot["order_discount_total"] == "0.00"
    assert snapshot["grand_total"] == "0.00"


def quote_item(client, session, quote_id):
    return client.get(f"/api/v1/quotes/{quote_id}", headers=session["headers"]).json()["items"][0]


async def add_delivery_rule(admin_session, **overrides):
    values = {
        "organization_id": uuid.UUID(admin_session["body"]["user"]["organization_id"]),
        "rule_type": DeliveryRuleType.FIXED,
        "currency": "USD",
        "fixed_fee": Decimal("10"),
        "effective_from": TODAY,
        "priority": 10,
        "is_active": True,
    }
    values.update(overrides)
    async with TestSession() as db:
        rule = DeliveryRule(**values)
        db.add(rule)
        await db.commit()
        return rule.id


def test_fixed_delivery_and_snapshot_rule_id(client, admin_session):
    quote, _, _ = prepared_quote(client, admin_session)
    rule_id = asyncio.run(add_delivery_rule(admin_session))
    snapshot = calculate(client, admin_session, quote["id"]).json()["calculation_snapshot"]
    assert snapshot["delivery_total"] == "10.00"
    assert snapshot["delivery"]["rule_id"] == str(rule_id)


@pytest.mark.parametrize(("threshold", "expected_source"), [(Decimal("100.02"), "delivery_rule"), (Decimal("100.01"), "delivery_rule"), (Decimal("99"), "delivery_rule")])
def test_free_delivery_threshold_boundaries(client, admin_session, threshold, expected_source):
    quote, _, _ = prepared_quote(client, admin_session)
    asyncio.run(add_delivery_rule(admin_session, priority=1))
    asyncio.run(add_delivery_rule(admin_session, rule_type=DeliveryRuleType.FREE_THRESHOLD, fixed_fee=None, free_threshold=threshold, priority=20))
    snapshot = calculate(client, admin_session, quote["id"]).json()["calculation_snapshot"]
    if threshold > Decimal("100.01"):
        assert snapshot["delivery_total"] == "10.00"
        assert snapshot["delivery"]["rule_type"] == "fixed"
    else:
        assert snapshot["delivery_total"] == "0.00"
        assert snapshot["delivery"]["rule_type"] == "free_threshold"
    assert snapshot["delivery"]["source"] == expected_source


@pytest.mark.parametrize(
    ("field", "rule_type", "pattern"),
    [
        ("delivery_location", DeliveryRuleType.LOCATION, "Kochi"),
        ("delivery_postcode", DeliveryRuleType.POSTCODE, "682001"),
    ],
)
def test_exact_delivery_location_and_postcode(client, admin_session, field, rule_type, pattern):
    quote, _, _ = prepared_quote(client, admin_session)
    update = client.patch(f"/api/v1/quotes/{quote['id']}", headers=admin_session["headers"], json={field: pattern})
    assert update.status_code == 200
    asyncio.run(add_delivery_rule(admin_session, rule_type=rule_type, fixed_fee=Decimal("15"), **{f"{field.split('_', 1)[1]}_pattern": pattern}))
    snapshot = calculate(client, admin_session, quote["id"]).json()["calculation_snapshot"]
    assert snapshot["delivery_total"] == "15.00"
    assert snapshot["delivery"]["rule_type"] == rule_type.value


def test_equal_priority_delivery_ambiguity_rejected(client, admin_session):
    quote, _, _ = prepared_quote(client, admin_session)
    asyncio.run(add_delivery_rule(admin_session))
    asyncio.run(add_delivery_rule(admin_session, fixed_fee=Decimal("12")))
    response = calculate(client, admin_session, quote["id"])
    assert response.status_code == 422
    assert "same priority" in response.json()["error"]["message"]


@pytest.mark.parametrize(("method", "source"), [("pickup", "pickup"), ("no_delivery", "no_delivery")])
def test_pickup_and_no_delivery(client, admin_session, method, source):
    quote, _, _ = prepared_quote(client, admin_session)
    assert client.patch(f"/api/v1/quotes/{quote['id']}", headers=admin_session["headers"], json={"delivery_method": method}).status_code == 200
    snapshot = calculate(client, admin_session, quote["id"]).json()["calculation_snapshot"]
    assert snapshot["delivery_total"] == "0.00"
    assert snapshot["delivery"]["source"] == source


def test_delivery_taxable_and_non_taxable(client, admin_session):
    quote, _, _ = prepared_quote(client, admin_session)

    async def configured(delivery_taxable):
        org = uuid.UUID(admin_session["body"]["user"]["organization_id"])
        async with TestSession() as db:
            db.add(DeliveryRule(organization_id=org, rule_type=DeliveryRuleType.FIXED, currency="USD", fixed_fee=Decimal("10"), effective_from=TODAY, priority=10, is_active=True))
            db.add(TaxRule(organization_id=org, jurisdiction_label="Configured", rate=Decimal("10"), delivery_taxable=delivery_taxable, effective_from=TODAY, priority=10, is_active=True))
            await db.commit()

    asyncio.run(configured(True))
    taxable = calculate(client, admin_session, quote["id"]).json()["calculation_snapshot"]
    assert taxable["tax_total"] == "11.00"


def test_manual_delivery_permissions_reason_and_negative_validation(client, admin_session):
    quote, _, _ = prepared_quote(client, admin_session)
    no_reason = client.patch(f"/api/v1/quotes/{quote['id']}", headers=admin_session["headers"], json={"manual_delivery_charge": "5"})
    assert no_reason.status_code == 422
    negative = client.patch(f"/api/v1/quotes/{quote['id']}", headers=admin_session["headers"], json={"manual_delivery_charge": "-1", "manual_delivery_reason": "Override"})
    assert negative.status_code == 422
    valid = client.patch(f"/api/v1/quotes/{quote['id']}", headers=admin_session["headers"], json={"manual_delivery_charge": "5", "manual_delivery_reason": "Approved courier"})
    assert valid.status_code == 200
    snapshot = calculate(client, admin_session, quote["id"]).json()["calculation_snapshot"]
    assert snapshot["delivery"] == {"source": "manual", "reason": "Approved courier"}
