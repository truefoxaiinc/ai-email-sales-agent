from datetime import date, timedelta

from fastapi.testclient import TestClient


def test_registration_login_invalid_login_and_protected_endpoint(client: TestClient) -> None:
    registration = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Alpha Corp",
            "full_name": "Alice Admin",
            "email": "alice@example.com",
            "password": "SecurePass123!",
        },
    )
    assert registration.status_code == 201
    assert "password_hash" not in registration.text
    assert client.get("/api/v1/auth/me").status_code == 401

    invalid = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "wrong"},
    )
    assert invalid.status_code == 401

    login = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "SecurePass123!"},
    )
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 200


def test_customer_and_contact_crud(client: TestClient, admin_session: dict) -> None:
    headers = admin_session["headers"]
    created = client.post(
        "/api/v1/customers",
        headers=headers,
        json={"company_name": "Northwind", "customer_code": "NW-1"},
    )
    assert created.status_code == 201
    customer_id = created.json()["id"]
    assert client.get("/api/v1/customers", headers=headers).json()["total"] == 1
    assert client.patch(
        f"/api/v1/customers/{customer_id}",
        headers=headers,
        json={"phone": "555-0100"},
    ).json()["phone"] == "555-0100"

    contact = client.post(
        f"/api/v1/customers/{customer_id}/contacts",
        headers=headers,
        json={"full_name": "Pat Buyer", "email": "pat@example.com", "is_primary": True},
    )
    assert contact.status_code == 201
    contact_id = contact.json()["id"]
    assert len(client.get(f"/api/v1/customers/{customer_id}/contacts", headers=headers).json()) == 1
    assert client.patch(
        f"/api/v1/customer-contacts/{contact_id}",
        headers=headers,
        json={"job_title": "Buyer"},
    ).json()["job_title"] == "Buyer"
    assert client.delete(f"/api/v1/customer-contacts/{contact_id}", headers=headers).status_code == 204
    assert client.delete(f"/api/v1/customers/{customer_id}", headers=headers).status_code == 204


def test_product_price_history_and_expired_filter(client: TestClient, admin_session: dict) -> None:
    headers = admin_session["headers"]
    product = client.post(
        "/api/v1/products",
        headers=headers,
        json={"sku": "P-1", "name": "Pump", "unit": "each"},
    )
    assert product.status_code == 201
    product_id = product.json()["id"]
    assert client.patch(
        f"/api/v1/products/{product_id}",
        headers=headers,
        json={"category": "Equipment"},
    ).json()["category"] == "Equipment"

    expired = client.post(
        f"/api/v1/products/{product_id}/prices",
        headers=headers,
        json={
            "currency": "usd",
            "unit_price": "10.50",
            "minimum_quantity": 1,
            "effective_from": str(date.today() - timedelta(days=10)),
            "effective_until": str(date.today() - timedelta(days=1)),
        },
    )
    assert expired.status_code == 201
    assert expired.json()["is_current"] is False
    current = client.post(
        f"/api/v1/products/{product_id}/prices",
        headers=headers,
        json={
            "currency": "USD",
            "unit_price": "12.00",
            "minimum_quantity": 1,
            "effective_from": str(date.today()),
        },
    )
    assert current.status_code == 201
    history = client.get(f"/api/v1/products/{product_id}/prices", headers=headers).json()
    current_prices = client.get(
        f"/api/v1/products/{product_id}/prices?current_only=true", headers=headers
    ).json()
    assert len(history) == 2
    assert len(current_prices) == 1
    assert current_prices[0]["is_current"] is True
    assert client.delete(f"/api/v1/products/{product_id}", headers=headers).status_code == 204


def test_permissions_and_organization_isolation(client: TestClient, admin_session: dict) -> None:
    admin_headers = admin_session["headers"]
    second = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Other Corp",
            "full_name": "Other Admin",
            "email": "other@example.com",
            "password": "SecurePass123!",
        },
    ).json()
    other_headers = {"Authorization": f"Bearer {second['access_token']}"}
    foreign_customer = client.post(
        "/api/v1/customers",
        headers=other_headers,
        json={"company_name": "Secret Customer", "customer_code": "SECRET"},
    ).json()
    assert client.get(
        f"/api/v1/customers/{foreign_customer['id']}", headers=admin_headers
    ).status_code == 404
    assert client.get("/api/v1/customers", headers=admin_headers).json()["total"] == 0

    agent = client.post(
        "/api/v1/organization/users",
        headers=admin_headers,
        json={
            "full_name": "Sales Agent",
            "email": "agent@example.com",
            "password": "SecurePass123!",
            "role": "sales_agent",
        },
    )
    assert agent.status_code == 201
    agent_login = client.post(
        "/api/v1/auth/login",
        json={"email": "agent@example.com", "password": "SecurePass123!"},
    ).json()
    agent_headers = {"Authorization": f"Bearer {agent_login['access_token']}"}
    assert client.get("/api/v1/customers", headers=agent_headers).status_code == 200
    assert client.post(
        "/api/v1/customers",
        headers=agent_headers,
        json={"company_name": "Forbidden", "customer_code": "NOPE"},
    ).status_code == 403
    assert client.get("/api/v1/organization/users", headers=agent_headers).status_code == 403
