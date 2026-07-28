import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime

import bleach
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, require_roles
from app.api.v1.email import connected_account
from app.api.v1.gmail import get_gmail_service
from app.db.session import get_db
from app.integrations.ai import AIProvider, AIProviderError, create_ai_provider
from app.integrations.gmail import GmailIntegrationError, GmailService
from app.models.ai import AIReplyDraft, ApprovalStatus, EmailAnalysis, ProcessingStatus
from app.models.email import EmailMessage, EmailThread, MessageDirection
from app.models.user import User, UserRole
from app.schemas.ai import (
    AIReplyResponse, AIReplyUpdate, AnalysisResponse, AnalyzeRequest,
    GenerateReplyRequest, RegenerateReplyRequest, RejectReplyRequest,
)
from app.services.ai_analysis import add_usage, analyze_message
from app.services.ai_replies import generate_ai_reply, latest_incoming
from app.services.audit import add_audit_log
from app.models.quote import QuoteDocument
from app.models.quote import Quote, QuoteStatus
from app.services.quote_documents import LocalQuoteStorage

router = APIRouter(prefix="/email", tags=["email-ai"])
APPROVERS = (UserRole.ADMIN, UserRole.SALES_MANAGER, UserRole.REVIEWER)
ALLOWED_HTML = ["p", "br", "strong", "em", "ul", "ol", "li", "blockquote"]


async def get_ai_provider() -> AsyncIterator[AIProvider]:
    provider = create_ai_provider()
    try:
        yield provider
    finally:
        await provider.close()


async def tenant_message(db: AsyncSession, organization_id: uuid.UUID, message_id: uuid.UUID, lock: bool = False) -> EmailMessage:
    query = select(EmailMessage).where(EmailMessage.id == message_id, EmailMessage.organization_id == organization_id)
    if lock:
        query = query.with_for_update()
    message = await db.scalar(query)
    if not message:
        raise HTTPException(status_code=404, detail="Email message not found")
    return message


async def tenant_thread(db: AsyncSession, organization_id: uuid.UUID, thread_id: uuid.UUID) -> EmailThread:
    thread = await db.scalar(select(EmailThread).where(EmailThread.id == thread_id, EmailThread.organization_id == organization_id))
    if not thread:
        raise HTTPException(status_code=404, detail="Email thread not found")
    return thread


async def latest_analysis(db: AsyncSession, organization_id: uuid.UUID, *, message_id: uuid.UUID | None = None, thread_id: uuid.UUID | None = None) -> EmailAnalysis | None:
    filters = [EmailAnalysis.organization_id == organization_id]
    filters.append(EmailAnalysis.email_message_id == message_id if message_id else EmailAnalysis.thread_id == thread_id)
    return await db.scalar(
        select(EmailAnalysis)
        .where(*filters)
        .order_by(
            EmailAnalysis.analyzed_at.desc(),
            EmailAnalysis.created_at.desc(),
        )
    )


@router.post("/messages/{message_id}/analyze", response_model=AnalysisResponse)
async def analyze_email_message(
    message_id: uuid.UUID,
    payload: AnalyzeRequest = AnalyzeRequest(),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    provider: AIProvider = Depends(get_ai_provider),
) -> EmailAnalysis:
    message = await tenant_message(db, user.organization_id, message_id, lock=True)
    if message.direction != MessageDirection.INCOMING:
        raise HTTPException(status_code=422, detail="Only incoming messages can be analyzed")
    return await analyze_message(db, message, user.id, provider, payload.force)


@router.post("/threads/{thread_id}/analyze", response_model=AnalysisResponse)
async def analyze_email_thread(
    thread_id: uuid.UUID,
    payload: AnalyzeRequest = AnalyzeRequest(),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    provider: AIProvider = Depends(get_ai_provider),
) -> EmailAnalysis:
    await tenant_thread(db, user.organization_id, thread_id)
    message = await latest_incoming(db, user.organization_id, thread_id)
    if not message:
        raise HTTPException(status_code=422, detail="Thread has no incoming message")
    return await analyze_message(db, message, user.id, provider, payload.force)


@router.get("/messages/{message_id}/analysis", response_model=AnalysisResponse)
async def get_message_analysis(message_id: uuid.UUID, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> EmailAnalysis:
    await tenant_message(db, user.organization_id, message_id)
    analysis = await latest_analysis(db, user.organization_id, message_id=message_id)
    if not analysis:
        raise HTTPException(status_code=404, detail="Email analysis not found")
    return analysis


@router.get("/threads/{thread_id}/analysis", response_model=AnalysisResponse)
async def get_thread_analysis(thread_id: uuid.UUID, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> EmailAnalysis:
    await tenant_thread(db, user.organization_id, thread_id)
    analysis = await latest_analysis(db, user.organization_id, thread_id=thread_id)
    if not analysis:
        raise HTTPException(status_code=404, detail="Email analysis not found")
    return analysis


@router.post("/threads/{thread_id}/generate-ai-reply", response_model=AIReplyResponse, status_code=201)
async def create_ai_reply(
    thread_id: uuid.UUID,
    payload: GenerateReplyRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    provider: AIProvider = Depends(get_ai_provider),
) -> AIReplyDraft:
    thread = await tenant_thread(db, user.organization_id, thread_id)
    analysis = await latest_analysis(db, user.organization_id, thread_id=thread_id)
    if not analysis or analysis.processing_status != ProcessingStatus.COMPLETED:
        raise HTTPException(status_code=409, detail="Complete email analysis before generating a reply")
    try:
        return await generate_ai_reply(db, thread, analysis, user.id, provider, payload.tone, payload.language, payload.additional_instructions)
    except AIProviderError as error:
        add_usage(db, user.organization_id, user.id, "generate_reply", provider, None, None, False, type(error).__name__)
        add_audit_log(db, user.organization_id, user.id, "ai_reply_generation_failed", "email_thread", thread.id, {"error_type": type(error).__name__})
        await db.commit()
        raise HTTPException(status_code=503, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.get("/threads/{thread_id}/ai-replies", response_model=list[AIReplyResponse])
async def list_ai_replies(thread_id: uuid.UUID, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> list[AIReplyDraft]:
    await tenant_thread(db, user.organization_id, thread_id)
    return list((await db.scalars(select(AIReplyDraft).where(AIReplyDraft.organization_id == user.organization_id, AIReplyDraft.thread_id == thread_id).order_by(AIReplyDraft.created_at.desc()))).all())


async def tenant_draft(db: AsyncSession, organization_id: uuid.UUID, draft_id: uuid.UUID, lock: bool = False) -> AIReplyDraft:
    query = select(AIReplyDraft).where(AIReplyDraft.id == draft_id, AIReplyDraft.organization_id == organization_id)
    if lock:
        query = query.with_for_update()
    draft = await db.scalar(query)
    if not draft:
        raise HTTPException(status_code=404, detail="AI reply draft not found")
    return draft


@router.get("/ai-replies/{draft_id}", response_model=AIReplyResponse)
async def get_ai_reply(draft_id: uuid.UUID, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> AIReplyDraft:
    return await tenant_draft(db, user.organization_id, draft_id)


@router.patch("/ai-replies/{draft_id}", response_model=AIReplyResponse)
async def update_ai_reply(draft_id: uuid.UUID, payload: AIReplyUpdate, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> AIReplyDraft:
    draft = await tenant_draft(db, user.organization_id, draft_id, lock=True)
    if draft.approval_status in {ApprovalStatus.REJECTED, ApprovalStatus.SENT}:
        raise HTTPException(status_code=409, detail="Rejected or sent drafts cannot be edited")
    values = payload.model_dump(exclude_unset=True)
    for key in ("recipient_emails", "cc_emails"):
        if key in values:
            values[key] = [str(item) for item in values[key]]
    if "html_body" in values:
        values["html_body"] = bleach.clean(values["html_body"], tags=ALLOWED_HTML, attributes={}, strip=True)
    for key, value in values.items():
        setattr(draft, key, value)
    if not draft.recipient_emails or not draft.subject.strip() or not draft.text_body.strip():
        raise HTTPException(status_code=422, detail="Recipients, subject, and text body are required")
    draft.approval_status = ApprovalStatus.EDITED
    draft.reviewed_by_user_id = user.id
    draft.approved_by_user_id = None
    draft.approved_at = None
    add_audit_log(db, user.organization_id, user.id, "ai_reply_edited", "ai_reply_draft", draft.id, {"thread_id": str(draft.thread_id)})
    await db.commit()
    await db.refresh(draft)
    return draft


@router.post("/ai-replies/{draft_id}/regenerate", response_model=AIReplyResponse, status_code=201)
async def regenerate_ai_reply(draft_id: uuid.UUID, payload: RegenerateReplyRequest, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db), provider: AIProvider = Depends(get_ai_provider)) -> AIReplyDraft:
    source = await tenant_draft(db, user.organization_id, draft_id)
    if source.approval_status == ApprovalStatus.SENT:
        raise HTTPException(status_code=409, detail="Sent drafts cannot be regenerated")
    thread = await tenant_thread(db, user.organization_id, source.thread_id)
    analysis = await latest_analysis(db, user.organization_id, thread_id=thread.id)
    if not analysis or analysis.processing_status != ProcessingStatus.COMPLETED:
        raise HTTPException(status_code=409, detail="A completed analysis is required")
    try:
        return await generate_ai_reply(db, thread, analysis, user.id, provider, payload.tone or source.tone, payload.language or source.language, payload.revision_instructions, source)
    except AIProviderError as error:
        add_usage(db, user.organization_id, user.id, "revise_reply", provider, None, None, False, type(error).__name__)
        add_audit_log(db, user.organization_id, user.id, "ai_reply_generation_failed", "ai_reply_draft", source.id, {"error_type": type(error).__name__})
        await db.commit()
        raise HTTPException(status_code=503, detail=str(error)) from error


@router.post("/ai-replies/{draft_id}/approve", response_model=AIReplyResponse)
async def approve_ai_reply(draft_id: uuid.UUID, user: User = Depends(require_roles(*APPROVERS)), db: AsyncSession = Depends(get_db)) -> AIReplyDraft:
    draft = await tenant_draft(db, user.organization_id, draft_id, lock=True)
    if draft.approval_status not in {ApprovalStatus.PENDING_REVIEW, ApprovalStatus.EDITED}:
        raise HTTPException(status_code=409, detail="This draft cannot be approved")
    if not draft.recipient_emails or not draft.subject.strip() or not draft.text_body.strip():
        raise HTTPException(status_code=422, detail="Complete draft content is required before approval")
    draft.approval_status = ApprovalStatus.APPROVED
    draft.reviewed_by_user_id = user.id
    draft.approved_by_user_id = user.id
    draft.approved_at = datetime.now(UTC)
    add_audit_log(db, user.organization_id, user.id, "ai_reply_approved", "ai_reply_draft", draft.id, {"thread_id": str(draft.thread_id)})
    await db.commit()
    await db.refresh(draft)
    return draft


@router.post("/ai-replies/{draft_id}/reject", response_model=AIReplyResponse)
async def reject_ai_reply(draft_id: uuid.UUID, payload: RejectReplyRequest, user: User = Depends(require_roles(*APPROVERS)), db: AsyncSession = Depends(get_db)) -> AIReplyDraft:
    draft = await tenant_draft(db, user.organization_id, draft_id, lock=True)
    if draft.approval_status == ApprovalStatus.SENT:
        raise HTTPException(status_code=409, detail="Sent drafts cannot be rejected")
    draft.approval_status = ApprovalStatus.REJECTED
    draft.reviewed_by_user_id = user.id
    draft.rejection_reason = payload.reason
    draft.approved_by_user_id = None
    draft.approved_at = None
    add_audit_log(db, user.organization_id, user.id, "ai_reply_rejected", "ai_reply_draft", draft.id, {"thread_id": str(draft.thread_id)})
    await db.commit()
    await db.refresh(draft)
    return draft


@router.post("/ai-replies/{draft_id}/send", response_model=AIReplyResponse)
async def send_ai_reply(draft_id: uuid.UUID, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db), gmail: GmailService = Depends(get_gmail_service)) -> AIReplyDraft:
    draft = await tenant_draft(db, user.organization_id, draft_id, lock=True)
    if draft.approval_status == ApprovalStatus.SENT:
        raise HTTPException(status_code=409, detail="This draft has already been sent")
    if draft.approval_status != ApprovalStatus.APPROVED:
        raise HTTPException(status_code=409, detail="AI reply must be approved before sending")
    account = await connected_account(db, user.organization_id)
    if account.id != draft.email_account_id:
        raise HTTPException(status_code=409, detail="The Gmail account for this draft is unavailable")
    thread = await tenant_thread(db, user.organization_id, draft.thread_id)
    reply_to = await tenant_message(db, user.organization_id, draft.reply_to_message_id)
    references = " ".join(filter(None, [reply_to.references_header, reply_to.internet_message_id]))
    attachments = None
    if draft.quote_document_id:
        document = await db.scalar(select(QuoteDocument).where(
            QuoteDocument.id == draft.quote_document_id,
            QuoteDocument.organization_id == user.organization_id,
        ))
        if not document:
            raise HTTPException(status_code=409, detail="Approved quotation attachment is unavailable")
        try:
            attachment_data = LocalQuoteStorage().read(document.storage_path, document.file_hash)
        except (FileNotFoundError, ValueError) as error:
            raise HTTPException(status_code=409, detail="Approved quotation attachment is unavailable") from error
        attachments = [(document.file_name, "application/pdf", attachment_data)]
    try:
        response = await gmail.send_thread_reply(
            account, db, thread.provider_thread_id,
            recipients=draft.recipient_emails, cc=draft.cc_emails, subject=draft.subject,
            text_body=draft.text_body, html_body=draft.html_body,
            in_reply_to=reply_to.internet_message_id, references=references or None,
            attachments=attachments,
        )
        draft.approval_status = ApprovalStatus.SENT
        draft.gmail_response_id = response.get("id")
        draft.sent_at = datetime.now(UTC)
        draft.error_message = None
        quotation = await db.scalar(select(Quote).where(
            Quote.organization_id == user.organization_id,
            Quote.email_draft_id == draft.id,
        ))
        if quotation:
            quotation.status = QuoteStatus.SENT
            quotation.sent_at = draft.sent_at
        add_audit_log(db, user.organization_id, user.id, "ai_reply_sent", "ai_reply_draft", draft.id, {"thread_id": str(thread.id), "gmail_response_id": draft.gmail_response_id})
        await db.commit()
        await db.refresh(draft)
        return draft
    except GmailIntegrationError as error:
        draft.error_message = str(error)[:500]
        add_audit_log(db, user.organization_id, user.id, "ai_reply_send_failed", "ai_reply_draft", draft.id, {"thread_id": str(thread.id), "error_type": type(error).__name__})
        await db.commit()
        raise HTTPException(status_code=502, detail=str(error)) from error
