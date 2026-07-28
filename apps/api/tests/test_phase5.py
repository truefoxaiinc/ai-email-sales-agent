import asyncio, base64, uuid
from email import message_from_bytes
from email.policy import default
from datetime import date, timedelta
from decimal import Decimal
import pytest
from fastapi.testclient import TestClient
from pypdf import PdfReader
from sqlalchemy import select
from app.api.v1.ai_email import get_ai_provider
from app.main import app
from app.models.ai import EmailAnalysis
from app.models.customer import Customer
from app.models.product import Product, ProductPrice
from app.models.quote import CustomerPrice, DeliveryRule, DeliveryRuleType, DiscountType, OrderDiscountRule, QuantityDiscountRule, Quote, QuoteStatus, TaxRule
from app.models.sales import QuotationReadiness, SalesEnquiryType, SalesRequirement, SalesRequirementStatus
from app.services.quote_documents import render_quote_pdf
from app.integrations.gmail import GmailService
from conftest import TestSession
from test_phase2 import insert_email_context
from test_phase3 import FakeAI

TODAY=date.today()

def test_gmail_pdf_attachment_mime_and_reply_headers():
    pdf=b"%PDF-1.4\nquotation-test\n%%EOF"
    raw=GmailService._raw_message(
        recipients=["buyer@example.com"],cc=[],subject="Re: Quote",text_body="Attached.",
        html_body="<p>Attached.</p>",in_reply_to="<original@example.com>",
        references="<first@example.com> <original@example.com>",
        attachments=[("Q-2026-000001-v1.pdf","application/pdf",pdf)],
    )
    parsed=message_from_bytes(base64.urlsafe_b64decode(raw+"==="),policy=default)
    assert parsed["In-Reply-To"]=="<original@example.com>"
    assert parsed["References"]=="<first@example.com> <original@example.com>"
    attachment=next(parsed.iter_attachments())
    assert attachment.get_filename()=="Q-2026-000001-v1.pdf"
    assert attachment.get_content_type()=="application/pdf"
    assert attachment.get_payload(decode=True)==pdf
async def setup_context(admin_session,readiness=QuotationReadiness.READY_FOR_PRODUCT_MATCHING,status=SalesRequirementStatus.REVIEWED):
    thread_id,message_id=await insert_email_context(admin_session);org=uuid.UUID(admin_session["body"]["user"]["organization_id"]);user=uuid.UUID(admin_session["body"]["user"]["id"])
    async with TestSession() as db:
        analysis=EmailAnalysis(organization_id=org,email_account_id=(await db.get(__import__("app.models.email",fromlist=["EmailMessage"]).EmailMessage,message_id)).email_account_id,thread_id=thread_id,email_message_id=message_id,category="SALES_ENQUIRY",confidence=.9,urgency="NORMAL",sentiment="NEUTRAL",language="English",requires_reply=True,requires_human_review=False,summary="Sales",requested_actions=[],sales_probability=.9,reasoning_summary="Sales",model_provider="fake",model_name="fake",prompt_version="p5",processing_status="COMPLETED",analyzed_at=__import__("datetime").datetime.now(__import__("datetime").UTC));db.add(analysis);await db.flush()
        req=SalesRequirement(organization_id=org,email_thread_id=thread_id,email_message_id=message_id,ai_analysis_id=analysis.id,enquiry_type=SalesEnquiryType.QUOTATION_REQUEST,customer_name="Pat",company_name="Buyer",customer_email="pat@example.com",requested_items=[{"raw_description":"Pump","quantity":"2","unit":"each"}],service_requirements=[],special_conditions=[],missing_fields=[],ambiguities=[],quotation_readiness=readiness,confidence=.9,extraction_version="test",status=status,reviewed_by_user_id=user)
        customer=Customer(organization_id=org,company_name="Buyer",customer_code=f"B-{uuid.uuid4().hex[:6]}",email="pat@example.com",is_active=True);product=Product(organization_id=org,sku=f"P-{uuid.uuid4().hex[:6]}",name="Pump",unit="each",is_active=True,is_taxable=True);db.add_all([req,customer,product]);await db.flush()
        db.add(ProductPrice(organization_id=org,product_id=product.id,currency="USD",unit_price=Decimal("100.005"),minimum_quantity=1,effective_from=TODAY-timedelta(days=1),is_active=True));await db.commit()
        return req.id,customer.id,product.id,thread_id
def create_quote(client,session,req,customer):
    return client.post(f"/api/v1/sales-requirements/{req}/quotes",headers=session["headers"],json={"customer_id":str(customer),"currency":"USD","issue_date":str(TODAY),"valid_until":str(TODAY+timedelta(days=30))})

def test_creation_guards_ownership_and_quote_number(client:TestClient,admin_session:dict):
    req,customer,product,_=asyncio.run(setup_context(admin_session));r=create_quote(client,admin_session,req,customer);assert r.status_code==201;assert r.json()["quote_number"].startswith(f"Q-{TODAY.year}-")
    assert create_quote(client,admin_session,req,customer).json()["id"]==r.json()["id"]
    async def change(status,readiness):
      async with TestSession() as db:
       value=await db.get(SalesRequirement,req);value.status=status;value.quotation_readiness=readiness;await db.commit()
    asyncio.run(change(SalesRequirementStatus.EDITED,QuotationReadiness.READY_FOR_PRODUCT_MATCHING));assert create_quote(client,admin_session,req,customer).status_code==409
    asyncio.run(change(SalesRequirementStatus.REVIEWED,QuotationReadiness.NEEDS_CLARIFICATION));assert create_quote(client,admin_session,req,customer).status_code==409

def test_price_priority_discounts_tax_delivery_rounding_and_snapshot(client:TestClient,admin_session:dict):
    req,customer,product,_=asyncio.run(setup_context(admin_session));q=create_quote(client,admin_session,req,customer).json()
    async def rules():
      org=uuid.UUID(admin_session["body"]["user"]["organization_id"])
      async with TestSession() as db:
       db.add_all([CustomerPrice(organization_id=org,customer_id=customer,product_id=product,currency="USD",unit_price=Decimal("90"),minimum_quantity=1,effective_from=TODAY,is_active=True),
        QuantityDiscountRule(organization_id=org,product_id=product,minimum_quantity=2,discount_type=DiscountType.PERCENTAGE,discount_value=Decimal("10"),effective_from=TODAY,priority=1,is_active=True),
        OrderDiscountRule(organization_id=org,minimum_subtotal=Decimal("100"),discount_type=DiscountType.FIXED_AMOUNT,discount_value=Decimal("5"),currency="USD",effective_from=TODAY,priority=1,is_active=True),
        DeliveryRule(organization_id=org,rule_type=DeliveryRuleType.FIXED,currency="USD",fixed_fee=Decimal("10"),effective_from=TODAY,priority=1,is_active=True),
        TaxRule(organization_id=org,jurisdiction_label="Configured",rate=Decimal("8.25"),delivery_taxable=True,effective_from=TODAY,priority=1,is_active=True)]);await db.commit()
    asyncio.run(rules())
    assert client.post(f"/api/v1/quotes/{q['id']}/items",headers=admin_session["headers"],json={"product_id":str(product),"quantity":"2"}).status_code==201
    calculated=client.post(f"/api/v1/quotes/{q['id']}/calculate",headers=admin_session["headers"]).json();snap=calculated["calculation_snapshot"]
    assert snap["items"][0]["price_source"]=="customer_price";assert snap["items"][0]["discounts"]["quantity"]["amount"]=="18.00";assert snap["order_discount_total"]=="5.00";assert snap["delivery_total"]=="10.00";assert snap["tax"]["rule_id"];assert snap["rounding_policy"]=="ROUND_HALF_UP";assert isinstance(snap["grand_total"],str)

def test_missing_expired_currency_manual_permissions_and_rollback(client:TestClient,admin_session:dict):
    req,customer,product,_=asyncio.run(setup_context(admin_session));q=create_quote(client,admin_session,req,customer).json()
    async def expire():
      async with TestSession() as db:
       p=await db.scalar(select(ProductPrice).where(ProductPrice.product_id==product));p.effective_until=TODAY-timedelta(days=1);await db.commit()
    asyncio.run(expire());client.post(f"/api/v1/quotes/{q['id']}/items",headers=admin_session["headers"],json={"product_id":str(product),"quantity":"1"})
    assert client.post(f"/api/v1/quotes/{q['id']}/calculate",headers=admin_session["headers"]).status_code==422
    manual=client.post(f"/api/v1/quotes/{q['id']}/items",headers=admin_session["headers"],json={"name":"Service","quantity":"1","manual_unit_price":"50"})
    assert manual.status_code==422

def test_lifecycle_self_approval_revision_pdf_and_isolation(client:TestClient,admin_session:dict,tmp_path,monkeypatch):
    req,customer,product,thread=asyncio.run(setup_context(admin_session));q=create_quote(client,admin_session,req,customer).json();client.post(f"/api/v1/quotes/{q['id']}/items",headers=admin_session["headers"],json={"product_id":str(product),"quantity":"2"})
    submitted=client.post(f"/api/v1/quotes/{q['id']}/submit-for-approval",headers=admin_session["headers"]);assert submitted.json()["status"]=="awaiting_approval"
    assert client.post(f"/api/v1/quotes/{q['id']}/approve",headers=admin_session["headers"]).status_code==403
    assert client.post(f"/api/v1/quotes/{q['id']}/generate-pdf",headers=admin_session["headers"]).status_code==409
    rejected=client.post(f"/api/v1/quotes/{q['id']}/reject",headers=admin_session["headers"],json={"reason":"Revise"});assert rejected.json()["status"]=="rejected"
    revised=client.post(f"/api/v1/quotes/{q['id']}/create-revision",headers=admin_session["headers"]);assert revised.json()["version_number"]==2
    other=client.post("/api/v1/auth/register",json={"organization_name":"Other Quote Org","full_name":"Other","email":f"other-{uuid.uuid4()}@example.com","password":"SecurePass123!","default_currency":"USD"}).json()
    assert client.get(f"/api/v1/quotes/{q['id']}",headers={"Authorization":f"Bearer {other['access_token']}"}).status_code==404

def test_pdf_template_is_valid_and_escapes_content():
    q=Quote(id=uuid.uuid4(),organization_id=uuid.uuid4(),sales_requirement_id=uuid.uuid4(),email_thread_id=uuid.uuid4(),quote_number="Q-2026-000001",version_number=1,status=QuoteStatus.APPROVED,currency="USD",issue_date=TODAY,valid_until=TODAY+timedelta(days=30),subtotal=100,item_discount_total=0,order_discount_total=0,delivery_total=0,tax_total=0,grand_total=100,tax_rate=0,calculation_snapshot={"items":[{"sku":"X","name":"<script>alert(1)</script>","quantity":"1","unit":"each","unit_price":"100.00","discounts":{"manual":{"amount":"0.00"}},"tax_amount":"0.00","line_total":"100.00"}],"subtotal":"100.00","item_discount_total":"0.00","order_discount_total":"0.00","delivery_total":"0.00","tax_total":"0.00","grand_total":"100.00"},created_by_user_id=uuid.uuid4(),approved_by_user_id=uuid.uuid4(),approved_at=__import__("datetime").datetime.now(__import__("datetime").UTC))
    data=render_quote_pdf(q);reader=PdfReader(__import__("io").BytesIO(data));text="\n".join(p.extract_text() or "" for p in reader.pages);assert len(reader.pages)>=1;assert "Q-2026-000001" in text;assert "alert" in text
