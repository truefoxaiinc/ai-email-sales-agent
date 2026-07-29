import html, json, uuid
from datetime import UTC, date, datetime
from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy import func, or_, select
from sqlalchemy.dialects.postgresql import insert as postgres_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.api.dependencies import get_current_user, require_roles
from app.db.session import get_db
from app.models.ai import AIReplyDraft, ApprovalStatus, GenerationStatus, ReplyTone
from app.models.customer import Customer, CustomerContact
from app.models.email import EmailMessage, EmailThread, MessageDirection
from app.models.organization import Organization
from app.models.product import Product
from app.models.quote import DiscountType, Quote, QuoteCounter, QuoteDocument, QuoteItem, QuoteStatus, QuoteVersion
from app.models.sales import QuotationReadiness, SalesRequirement, SalesRequirementStatus
from app.models.user import User, UserRole
from app.schemas.ai import AIReplyResponse
from app.schemas.common import Page
from app.schemas.quote import QuoteCreate, QuoteDocumentResponse, QuoteItemCreate, QuoteItemResponse, QuoteItemUpdate, QuoteResponse, QuoteUpdate, QuoteVersionResponse, RejectQuote
from app.services.audit import add_audit_log
from app.services.quote_calculation import calculate_quote
from app.services.quote_documents import LocalQuoteStorage, render_quote_pdf

router=APIRouter(tags=["quotes"])
EDITORS=(UserRole.ADMIN,UserRole.SALES_MANAGER,UserRole.SALES_AGENT)
APPROVERS=(UserRole.ADMIN,UserRole.SALES_MANAGER,UserRole.REVIEWER)
ELEVATED=(UserRole.ADMIN,UserRole.SALES_MANAGER)

# Helper functions for loading quotes, enforcing edit rules, generating numbers, and snapshotting state.
# Load a quote by ID for the current organization.
async def load_quote(db,org,id,lock=False):
    q=select(Quote).options(selectinload(Quote.items)).where(Quote.id==id,Quote.organization_id==org)
    if lock:q=q.with_for_update()
    value=await db.scalar(q)
    if not value: raise HTTPException(404,"Quotation not found")
    return value
# Enforce quote edit rules based on the current quote status.
def mutable(quote):
    if quote.status in {QuoteStatus.APPROVED,QuoteStatus.SENT,QuoteStatus.EXPIRED,QuoteStatus.CANCELLED}: raise HTTPException(409,"Create a revision before changing this quotation")
    if quote.status==QuoteStatus.REJECTED: raise HTTPException(409,"Create a revision before changing a rejected quotation")
    if quote.status==QuoteStatus.AWAITING_APPROVAL: quote.status=QuoteStatus.DRAFT; quote.submitted_snapshot=None
# Generate the next quotation number for a given organization and year.
async def next_number(db,org,year):
    values={"organization_id":org,"year":year,"next_value":1}
    dialect=db.get_bind().dialect.name
    if dialect=="postgresql":
        await db.execute(postgres_insert(QuoteCounter).values(**values).on_conflict_do_nothing(index_elements=["organization_id","year"]))
    elif dialect=="sqlite":
        await db.execute(sqlite_insert(QuoteCounter).values(**values).on_conflict_do_nothing(index_elements=["organization_id","year"]))
    else:
        existing=await db.get(QuoteCounter,{"organization_id":org,"year":year})
        if existing is None:
            db.add(QuoteCounter(**values))
            await db.flush()
    counter=await db.scalar(select(QuoteCounter).where(QuoteCounter.organization_id==org,QuoteCounter.year==year).with_for_update())
    if counter is None: raise RuntimeError("Unable to allocate quotation number")
    value=counter.next_value; counter.next_value+=1
    await db.flush(); return f"Q-{year}-{value:06d}"
# Create a serializable snapshot of a quote for auditing and approval tracking.
def snapshot(quote):
    return {"quote_number":quote.quote_number,"version_number":quote.version_number,"status":quote.status.value,
      "currency":quote.currency,"issue_date":str(quote.issue_date),"valid_until":str(quote.valid_until),
      "terms":{"payment":quote.payment_terms,"delivery":quote.delivery_terms,"warranty":quote.warranty_terms},
      "notes":{"internal":quote.internal_notes,"customer":quote.customer_notes},"calculation":quote.calculation_snapshot}

# Create a new quotation from a reviewed sales requirement.
@router.post("/sales-requirements/{requirement_id}/quotes",response_model=QuoteResponse,status_code=201)
async def create_quote(requirement_id:uuid.UUID,payload:QuoteCreate,user:User=Depends(require_roles(*EDITORS)),db:AsyncSession=Depends(get_db)):
    req=await db.scalar(select(SalesRequirement).where(SalesRequirement.id==requirement_id,SalesRequirement.organization_id==user.organization_id).with_for_update())
    if not req: raise HTTPException(404,"Sales requirement not found")
    if req.status!=SalesRequirementStatus.REVIEWED: raise HTTPException(409,"Sales requirement must be reviewed")
    if req.quotation_readiness!=QuotationReadiness.READY_FOR_PRODUCT_MATCHING: raise HTTPException(409,"Sales requirement is not ready for product matching")
    if not req.requested_items and not req.service_requirements: raise HTTPException(422,"At least one requested item or service is required")
    existing=await db.scalar(select(Quote).where(Quote.organization_id==user.organization_id,Quote.sales_requirement_id==req.id,Quote.status.not_in([QuoteStatus.CANCELLED,QuoteStatus.SUPERSEDED])))
    if existing:return await load_quote(db,user.organization_id,existing.id)
    if payload.customer_id and not await db.scalar(select(Customer.id).where(Customer.id==payload.customer_id,Customer.organization_id==user.organization_id)): raise HTTPException(404,"Customer not found")
    if payload.customer_contact_id and not await db.scalar(select(CustomerContact.id).where(CustomerContact.id==payload.customer_contact_id,CustomerContact.organization_id==user.organization_id)): raise HTTPException(404,"Customer contact not found")
    quote=Quote(organization_id=user.organization_id,sales_requirement_id=req.id,customer_id=payload.customer_id,customer_contact_id=payload.customer_contact_id,
      email_thread_id=req.email_thread_id,quote_number=await next_number(db,user.organization_id,payload.issue_date.year),version_number=1,status=QuoteStatus.DRAFT,
      **payload.model_dump(exclude={"customer_id","customer_contact_id"}),created_by_user_id=user.id,subtotal=0,item_discount_total=0,order_discount_total=0,delivery_total=0,tax_total=0,grand_total=0,tax_rate=0,calculation_snapshot={})
    db.add(quote); await db.flush(); add_audit_log(db,user.organization_id,user.id,"quote_created","quote",quote.id,{"quote_number":quote.quote_number,"version":1}); await db.commit()
    return await load_quote(db,user.organization_id,quote.id)

# List quotations with optional search and status filters.
@router.get("/quotes",response_model=Page[QuoteResponse])
async def list_quotes(page:int=Query(1,ge=1),page_size:int=Query(20,ge=1,le=100),search:str|None=None,status:QuoteStatus|None=None,user:User=Depends(get_current_user),db:AsyncSession=Depends(get_db)):
    filters=[Quote.organization_id==user.organization_id]
    if search: filters.append(Quote.quote_number.ilike(f"%{search}%"))
    if status: filters.append(Quote.status==status)
    total=await db.scalar(select(func.count()).select_from(Quote).where(*filters)) or 0
    values=list((await db.scalars(select(Quote).options(selectinload(Quote.items)).where(*filters).order_by(Quote.created_at.desc()).offset((page-1)*page_size).limit(page_size))).all())
    return Page(items=values,total=total,page=page,page_size=page_size)

# Retrieve a single quotation by ID.
@router.get("/quotes/{quote_id}",response_model=QuoteResponse)
async def get_quote(quote_id:uuid.UUID,user:User=Depends(get_current_user),db:AsyncSession=Depends(get_db)): return await load_quote(db,user.organization_id,quote_id)

# Update the main quote fields and reset the calculation snapshot.
@router.patch("/quotes/{quote_id}",response_model=QuoteResponse)
async def update_quote(quote_id:uuid.UUID,payload:QuoteUpdate,user:User=Depends(require_roles(*EDITORS)),db:AsyncSession=Depends(get_db)):
    quote=await load_quote(db,user.organization_id,quote_id,True); mutable(quote); values=payload.model_dump(exclude_unset=True)
    if any(k in values for k in ("order_discount_type","order_discount_value","manual_delivery_charge","tax_rate")) and user.role not in ELEVATED: raise HTTPException(403,"Commercial overrides require elevated permission")
    if values.get("order_discount_type")==DiscountType.PERCENTAGE and values.get("order_discount_value",0)>Decimal(str(__import__("app.core.config",fromlist=["get_settings"]).get_settings().max_manual_discount_percentage)): raise HTTPException(422,"Discount exceeds authorization limit")
    if values.get("order_discount_value") and not values.get("manual_order_discount_reason",quote.manual_order_discount_reason): raise HTTPException(422,"Manual order discount requires a reason")
    if "valid_until" in values and values["valid_until"]<quote.issue_date: raise HTTPException(422,"valid_until cannot be earlier than issue_date")
    if values.get("manual_delivery_charge") is not None and not values.get("manual_delivery_reason",quote.manual_delivery_reason): raise HTTPException(422,"Manual delivery charge requires a reason")
    for k,v in values.items():setattr(quote,k,v)
    quote.status=QuoteStatus.DRAFT; quote.calculation_snapshot={}
    add_audit_log(db,user.organization_id,user.id,"quote_updated","quote",quote.id,{"fields":sorted(values)}); await db.commit(); return await load_quote(db,user.organization_id,quote.id)

# Manage quote line items and their pricing details.
# Add a new line item to a quotation.
@router.post("/quotes/{quote_id}/items",response_model=QuoteItemResponse,status_code=201)
async def add_item(quote_id:uuid.UUID,payload:QuoteItemCreate,user:User=Depends(require_roles(*EDITORS)),db:AsyncSession=Depends(get_db)):
    quote=await load_quote(db,user.organization_id,quote_id,True); mutable(quote)
    product=None
    if payload.product_id:
        product=await db.scalar(select(Product).where(Product.id==payload.product_id,Product.organization_id==user.organization_id,Product.is_active.is_(True)))
        if not product: raise HTTPException(404,"Product not found")
    if not product and not payload.name: raise HTTPException(422,"A product or service name is required")
    if (payload.manual_unit_price is not None or payload.discount_value is not None) and user.role not in ELEVATED: raise HTTPException(403,"Manual prices and discounts require elevated permission")
    if payload.manual_unit_price is not None and not payload.manual_price_reason: raise HTTPException(422,"Manual price requires a reason")
    item=QuoteItem(organization_id=user.organization_id,quote_id=quote.id,product_id=payload.product_id,sku_snapshot=product.sku if product else None,
      name_snapshot=product.name if product else payload.name,description_snapshot=payload.description or (product.description if product else None),
      quantity=payload.quantity,unit=payload.unit or (product.unit if product else "each"),currency=quote.currency,unit_price=0,
      **payload.model_dump(exclude={"product_id","name","description","quantity","unit"}),discount_amount=0,taxable_amount=0,tax_rate=0,tax_amount=0,line_subtotal=0,line_total=0)
    db.add(item); quote.calculation_snapshot={}; add_audit_log(db,user.organization_id,user.id,"quote_item_added","quote",quote.id,{"product_id":str(product.id) if product else None}); await db.commit(); await db.refresh(item); return item

# Edit an existing quote line item.
@router.patch("/quotes/{quote_id}/items/{item_id}",response_model=QuoteItemResponse)
async def edit_item(quote_id:uuid.UUID,item_id:uuid.UUID,payload:QuoteItemUpdate,user:User=Depends(require_roles(*EDITORS)),db:AsyncSession=Depends(get_db)):
    quote=await load_quote(db,user.organization_id,quote_id,True); mutable(quote)
    item=await db.scalar(select(QuoteItem).where(QuoteItem.id==item_id,QuoteItem.quote_id==quote.id,QuoteItem.organization_id==user.organization_id))
    if not item: raise HTTPException(404,"Quote item not found")
    values=payload.model_dump(exclude_unset=True)
    if ("manual_unit_price" in values or "discount_value" in values) and user.role not in ELEVATED: raise HTTPException(403,"Manual prices and discounts require elevated permission")
    if values.get("manual_unit_price") is not None and not values.get("manual_price_reason",item.manual_price_reason): raise HTTPException(422,"Manual price requires a reason")
    if values.get("discount_value") is not None and not values.get("manual_discount_reason",item.manual_discount_reason): raise HTTPException(422,"Manual discount requires a reason")
    if values.get("discount_type")==DiscountType.PERCENTAGE and values.get("discount_value",0)>Decimal(str(__import__("app.core.config",fromlist=["get_settings"]).get_settings().max_manual_discount_percentage)): raise HTTPException(422,"Discount exceeds authorization limit")
    for k,v in values.items():
        if k=="name": item.name_snapshot=v
        elif k=="description": item.description_snapshot=v
        else: setattr(item,k,v)
    quote.calculation_snapshot={}; add_audit_log(db,user.organization_id,user.id,"quote_item_updated","quote",quote.id); await db.commit(); await db.refresh(item); return item

# Remove a line item from a quotation.
@router.delete("/quotes/{quote_id}/items/{item_id}",status_code=204)
async def remove_item(quote_id:uuid.UUID,item_id:uuid.UUID,user:User=Depends(require_roles(*EDITORS)),db:AsyncSession=Depends(get_db)):
    quote=await load_quote(db,user.organization_id,quote_id,True); mutable(quote)
    item=await db.scalar(select(QuoteItem).where(QuoteItem.id==item_id,QuoteItem.quote_id==quote.id,QuoteItem.organization_id==user.organization_id))
    if not item: raise HTTPException(404,"Quote item not found")
    await db.delete(item); quote.calculation_snapshot={}; add_audit_log(db,user.organization_id,user.id,"quote_item_removed","quote",quote.id); await db.commit()

# Recalculate and advance quotations through approval and revision states.
# Recalculate a quotation's commercial values.
@router.post("/quotes/{quote_id}/calculate",response_model=QuoteResponse)
async def calculate(quote_id:uuid.UUID,user:User=Depends(get_current_user),db:AsyncSession=Depends(get_db)):
    quote=await load_quote(db,user.organization_id,quote_id,True)
    if quote.status not in {QuoteStatus.DRAFT,QuoteStatus.AWAITING_APPROVAL}: raise HTTPException(409,"Quotation cannot be recalculated in its current state")
    try: await calculate_quote(db,quote)
    except ValueError as e: await db.rollback(); raise HTTPException(422,str(e)) from e
    add_audit_log(db,user.organization_id,user.id,"quote_recalculated","quote",quote.id,{"total":str(quote.grand_total),"currency":quote.currency}); await db.commit(); return await load_quote(db,user.organization_id,quote.id)

# Submit a draft quotation for approval.
@router.post("/quotes/{quote_id}/submit-for-approval",response_model=QuoteResponse)
async def submit(quote_id:uuid.UUID,user:User=Depends(require_roles(*EDITORS)),db:AsyncSession=Depends(get_db)):
    quote=await load_quote(db,user.organization_id,quote_id,True)
    if quote.status!=QuoteStatus.DRAFT: raise HTTPException(409,"Only draft quotations can be submitted")
    try: await calculate_quote(db,quote)
    except ValueError as e: await db.rollback(); raise HTTPException(422,str(e)) from e
    quote.submitted_snapshot=quote.calculation_snapshot; quote.status=QuoteStatus.AWAITING_APPROVAL; quote.submitted_by_user_id=user.id
    db.add(QuoteVersion(organization_id=user.organization_id,quote_id=quote.id,version_number=quote.version_number,snapshot=snapshot(quote),change_summary="Submitted for approval",created_by_user_id=user.id,created_at=datetime.now(UTC)))
    add_audit_log(db,user.organization_id,user.id,"quote_submitted","quote",quote.id); await db.commit(); return await load_quote(db,user.organization_id,quote.id)

# Approve an awaiting-approval quotation.
@router.post("/quotes/{quote_id}/approve",response_model=QuoteResponse)
async def approve(quote_id:uuid.UUID,user:User=Depends(require_roles(*APPROVERS)),db:AsyncSession=Depends(get_db)):
    quote=await load_quote(db,user.organization_id,quote_id,True)
    if quote.status!=QuoteStatus.AWAITING_APPROVAL: raise HTTPException(409,"Quotation is not awaiting approval")
    from app.core.config import get_settings
    if not get_settings().allow_self_approval and quote.created_by_user_id==user.id: raise HTTPException(403,"Self-approval is disabled")
    submitted=json.dumps(quote.submitted_snapshot,sort_keys=True)
    try: await calculate_quote(db,quote)
    except ValueError as e: await db.rollback(); raise HTTPException(422,str(e)) from e
    if json.dumps(quote.calculation_snapshot,sort_keys=True)!=submitted: await db.rollback(); raise HTTPException(409,"Commercial values changed after submission")
    quote.status=QuoteStatus.APPROVED; quote.approved_by_user_id=user.id; quote.approved_at=datetime.now(UTC)
    version=await db.scalar(select(QuoteVersion).where(QuoteVersion.quote_id==quote.id,QuoteVersion.version_number==quote.version_number))
    if version: version.snapshot=snapshot(quote); version.change_summary="Approved"
    add_audit_log(db,user.organization_id,user.id,"quote_approved","quote",quote.id,{"total":str(quote.grand_total),"currency":quote.currency}); await db.commit(); return await load_quote(db,user.organization_id,quote.id)

# Reject an awaiting-approval quotation with a reason.
@router.post("/quotes/{quote_id}/reject",response_model=QuoteResponse)
async def reject(quote_id:uuid.UUID,payload:RejectQuote,user:User=Depends(require_roles(*APPROVERS)),db:AsyncSession=Depends(get_db)):
    quote=await load_quote(db,user.organization_id,quote_id,True)
    if quote.status!=QuoteStatus.AWAITING_APPROVAL: raise HTTPException(409,"Quotation is not awaiting approval")
    quote.status=QuoteStatus.REJECTED; quote.rejected_by_user_id=user.id; quote.rejected_at=datetime.now(UTC); quote.rejection_reason=payload.reason
    add_audit_log(db,user.organization_id,user.id,"quote_rejected","quote",quote.id); await db.commit(); return await load_quote(db,user.organization_id,quote.id)

# Create a new revision of an approved, rejected, sent, or expired quotation.
@router.post("/quotes/{quote_id}/create-revision",response_model=QuoteResponse)
async def revision(quote_id:uuid.UUID,user:User=Depends(require_roles(*EDITORS)),db:AsyncSession=Depends(get_db)):
    quote=await load_quote(db,user.organization_id,quote_id,True)
    if quote.status not in {QuoteStatus.APPROVED,QuoteStatus.REJECTED,QuoteStatus.SENT,QuoteStatus.EXPIRED}: raise HTTPException(409,"This quotation does not require a revision")
    quote.version_number+=1; quote.status=QuoteStatus.DRAFT; quote.approved_by_user_id=None; quote.approved_at=None; quote.submitted_snapshot=None; quote.email_draft_id=None
    add_audit_log(db,user.organization_id,user.id,"quote_revision_created","quote",quote.id,{"version":quote.version_number}); await db.commit(); return await load_quote(db,user.organization_id,quote.id)

# Retrieve the version history for a quotation.
@router.get("/quotes/{quote_id}/versions",response_model=list[QuoteVersionResponse])
async def versions(quote_id:uuid.UUID,user:User=Depends(get_current_user),db:AsyncSession=Depends(get_db)):
    await load_quote(db,user.organization_id,quote_id)
    return list((await db.scalars(select(QuoteVersion).where(QuoteVersion.organization_id==user.organization_id,QuoteVersion.quote_id==quote_id).order_by(QuoteVersion.version_number.desc()))).all())

# Cancel a quotation that is not yet sent.
@router.post("/quotes/{quote_id}/cancel",response_model=QuoteResponse)
async def cancel(quote_id:uuid.UUID,user:User=Depends(require_roles(*EDITORS)),db:AsyncSession=Depends(get_db)):
    quote=await load_quote(db,user.organization_id,quote_id,True)
    if quote.status==QuoteStatus.SENT: raise HTTPException(409,"Sent quotations cannot be cancelled")
    quote.status=QuoteStatus.CANCELLED; add_audit_log(db,user.organization_id,user.id,"quote_cancelled","quote",quote.id); await db.commit(); return await load_quote(db,user.organization_id,quote.id)

@router.post("/quotes/{quote_id}/generate-pdf",response_model=QuoteDocumentResponse,status_code=201)
async def pdf(quote_id:uuid.UUID,user:User=Depends(get_current_user),db:AsyncSession=Depends(get_db)):
    quote=await load_quote(db,user.organization_id,quote_id,True)
    if quote.status!=QuoteStatus.APPROVED: raise HTTPException(409,"Only approved quotations can generate a final PDF")
    existing=await db.scalar(select(QuoteDocument).where(QuoteDocument.organization_id==user.organization_id,QuoteDocument.quote_id==quote.id,QuoteDocument.version_number==quote.version_number,QuoteDocument.is_final.is_(True)))
    if existing:return existing
    await calculate_quote(db,quote)
    if quote.calculation_snapshot!=quote.submitted_snapshot: raise HTTPException(409,"Approved calculation no longer matches")
    organization=await db.get(Organization,user.organization_id)
    customer=await db.get(Customer,quote.customer_id) if quote.customer_id else None
    contact=await db.get(CustomerContact,quote.customer_contact_id) if quote.customer_contact_id else None
    data=render_quote_pdf(quote,organization,customer,contact); path,digest,size=LocalQuoteStorage().save(user.organization_id,data)
    doc=QuoteDocument(organization_id=user.organization_id,quote_id=quote.id,version_number=quote.version_number,document_type="quotation_pdf",file_name=f"{quote.quote_number}-v{quote.version_number}.pdf",storage_path=path,file_hash=digest,file_size=size,generated_by_user_id=user.id,generated_at=datetime.now(UTC),is_final=True)
    db.add(doc); await db.flush(); add_audit_log(db,user.organization_id,user.id,"quote_pdf_generated","quote",quote.id,{"document_id":str(doc.id)}); await db.commit(); await db.refresh(doc); return doc

# List all stored documents for a quotation.
@router.get("/quotes/{quote_id}/documents",response_model=list[QuoteDocumentResponse])
async def documents(quote_id:uuid.UUID,user:User=Depends(get_current_user),db:AsyncSession=Depends(get_db)):
    await load_quote(db,user.organization_id,quote_id); return list((await db.scalars(select(QuoteDocument).where(QuoteDocument.organization_id==user.organization_id,QuoteDocument.quote_id==quote_id))).all())

# Download a stored quotation document.
@router.get("/quotes/{quote_id}/documents/{document_id}")
async def download(quote_id:uuid.UUID,document_id:uuid.UUID,user:User=Depends(get_current_user),db:AsyncSession=Depends(get_db)):
    await load_quote(db,user.organization_id,quote_id)
    doc=await db.scalar(select(QuoteDocument).where(QuoteDocument.id==document_id,QuoteDocument.quote_id==quote_id,QuoteDocument.organization_id==user.organization_id))
    if not doc: raise HTTPException(404,"Quotation document not found")
    try:data=LocalQuoteStorage().read(doc.storage_path,doc.file_hash)
    except (FileNotFoundError,ValueError) as e: raise HTTPException(410,"Quotation document is unavailable") from e
    add_audit_log(db,user.organization_id,user.id,"quote_pdf_downloaded","quote",quote_id,{"document_id":str(doc.id)}); await db.commit()
    return Response(data,media_type="application/pdf",headers={"Content-Disposition":f'attachment; filename="{doc.file_name}"'})

# Create an email draft for an approved quotation.
@router.post("/quotes/{quote_id}/create-email-draft",response_model=AIReplyResponse,status_code=201)
async def email_draft(quote_id:uuid.UUID,user:User=Depends(require_roles(*EDITORS)),db:AsyncSession=Depends(get_db)):
    quote=await load_quote(db,user.organization_id,quote_id,True)
    if quote.status!=QuoteStatus.APPROVED: raise HTTPException(409,"Only approved quotations can create an email draft")
    if quote.email_draft_id:
        existing=await db.get(AIReplyDraft,quote.email_draft_id)
        if existing:return existing
    try: await calculate_quote(db,quote)
    except ValueError as e: await db.rollback(); raise HTTPException(422,str(e)) from e
    if quote.calculation_snapshot!=quote.submitted_snapshot: await db.rollback(); raise HTTPException(409,"Approved calculation no longer matches")
    doc=await db.scalar(select(QuoteDocument).where(QuoteDocument.quote_id==quote.id,QuoteDocument.organization_id==user.organization_id,QuoteDocument.version_number==quote.version_number,QuoteDocument.is_final.is_(True)))
    if not doc: raise HTTPException(409,"Generate the approved quotation PDF first")
    message=await db.scalar(select(EmailMessage).where(EmailMessage.organization_id==user.organization_id,EmailMessage.thread_id==quote.email_thread_id,EmailMessage.direction==MessageDirection.INCOMING).order_by(EmailMessage.received_at.desc()))
    thread=await db.scalar(select(EmailThread).where(EmailThread.id==quote.email_thread_id,EmailThread.organization_id==user.organization_id))
    org=await db.get(Organization,user.organization_id)
    if not message or not message.sender_email or not thread: raise HTTPException(409,"Original email reply context is unavailable")
    name="Customer"; req=await db.get(SalesRequirement,quote.sales_requirement_id)
    if req and req.customer_name:name=req.customer_name
    body=f"Dear {name},\n\nThank you for your enquiry.\n\nPlease find attached quotation {quote.quote_number} for the requested products.\n\nThe quotation is valid until {quote.valid_until.strftime('%B %d, %Y')}. Please review the attached document and let us know if you need any clarification.\n\nBest regards,\n{org.name if org else 'Sales Team'}"
    draft=AIReplyDraft(organization_id=user.organization_id,email_account_id=message.email_account_id,thread_id=thread.id,reply_to_message_id=message.id,email_analysis_id=req.ai_analysis_id,
      recipient_emails=[message.sender_email],cc_emails=[],subject=thread.subject if thread.subject.lower().startswith("re:") else f"Re: {thread.subject}",
      text_body=body,html_body="<p>"+html.escape(body).replace("\n","<br>")+"</p>",tone=ReplyTone.PROFESSIONAL,language="English",model_provider="deterministic",
      model_name="quotation-email-template",prompt_version="quotation-email-v1",generation_status=GenerationStatus.COMPLETED,approval_status=ApprovalStatus.PENDING_REVIEW,
      generated_by_ai=False,quote_document_id=doc.id)
    db.add(draft); await db.flush(); quote.email_draft_id=draft.id; add_audit_log(db,user.organization_id,user.id,"quotation_email_draft_created","quote",quote.id,{"draft_id":str(draft.id),"document_id":str(doc.id)})
    await db.commit(); await db.refresh(draft); return draft
