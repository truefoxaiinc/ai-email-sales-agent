import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from sqlalchemy import exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.dependencies import get_current_user
from app.api.v1.gmail import get_gmail_service
from app.db.session import get_db
from app.integrations.gmail import GmailIntegrationError, GmailService
from app.models.email import (
    DraftStatus,
    EmailAccount,
    EmailAccountStatus,
    EmailAttachment,
    EmailDraft,
    EmailMessage,
    EmailThread,
    MessageDirection,
)
from app.models.ai import EmailAnalysis, EmailCategory, ProcessingStatus, Urgency
from app.models.user import User
from app.schemas.common import Page
from app.schemas.email import (
    DraftCreate,
    DraftResponse,
    MessageResponse,
    SyncStats,
    ThreadDetail,
    ThreadListItem,
)
from app.services.audit import add_audit_log
from app.services.email_sync import synchronize_inbox
from app.core.config import get_settings
from app.workers.ai_analysis import analyze_incoming_message_task

router = APIRouter(prefix="/email", tags=["email"])
settings = get_settings()


async def connected_account(
    db: AsyncSession, organization_id: uuid.UUID, lock: bool = False
) -> EmailAccount:
    query = select(EmailAccount).where(
            EmailAccount.organization_id == organization_id,
            EmailAccount.provider == "gmail",
            EmailAccount.status == EmailAccountStatus.CONNECTED,
        )
    if lock:
        query = query.with_for_update()
    account = await db.scalar(query)
    if account is None:
        raise HTTPException(status_code=409, detail="Connect Gmail before using the inbox")
    return account


@router.post("/sync", response_model=SyncStats)
async def sync_inbox(
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    gmail: GmailService = Depends(get_gmail_service),
) -> dict[str, int]:
    account = await connected_account(db, user.organization_id, lock=True)
    sync_started_at = datetime.now(UTC)
    try:
        result = await synchronize_inbox(db, account, user.id, gmail)
        if settings.auto_analyze_incoming_emails:
            message_ids = (
                await db.scalars(
                    select(EmailMessage.id).where(
                        EmailMessage.organization_id == user.organization_id,
                        EmailMessage.email_account_id == account.id,
                        EmailMessage.direction == MessageDirection.INCOMING,
                        EmailMessage.created_at >= sync_started_at,
                    )
                )
            ).all()
            for message_id in message_ids:
                background_tasks.add_task(analyze_incoming_message_task, message_id, user.organization_id, user.id)
        return result
    except GmailIntegrationError as error:
        await db.commit()
        raise HTTPException(status_code=502, detail=str(error)) from error


@router.get("/threads", response_model=Page[ThreadListItem])
async def list_threads(
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    search: str | None = Query(default=None, max_length=200),
    unread: bool | None = None,
    sender: str | None = Query(default=None, max_length=320),
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    has_attachments: bool | None = None,
    category: EmailCategory | None = None,
    urgency: Urgency | None = None,
    requires_reply: bool | None = None,
    analysis_status: ProcessingStatus | None = None,
    sales_related: bool | None = None,
    requires_human_review: bool | None = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Page[ThreadListItem]:
    if date_from and date_to and date_from > date_to:
        raise HTTPException(status_code=422, detail="date_from must not be after date_to")
    filters = [EmailThread.organization_id == user.organization_id]
    if search:
        term = f"%{search}%"
        filters.append(or_(EmailThread.subject.ilike(term), EmailThread.snippet.ilike(term)))
    if unread is not None:
        filters.append(EmailThread.unread == unread)
    if date_from:
        filters.append(EmailThread.last_message_at >= date_from)
    if date_to:
        filters.append(EmailThread.last_message_at <= date_to)
    message_filter = [
        EmailMessage.thread_id == EmailThread.id,
        EmailMessage.organization_id == user.organization_id,
    ]
    if sender:
        message_filter.append(EmailMessage.sender_email.ilike(f"%{sender}%"))
        filters.append(exists(select(EmailMessage.id).where(*message_filter)))
    if has_attachments is not None:
        attachment_exists = exists(
            select(EmailMessage.id).where(
                EmailMessage.thread_id == EmailThread.id,
                EmailMessage.has_attachments.is_(True),
            )
        )
        filters.append(attachment_exists if has_attachments else ~attachment_exists)
    latest_analysis_id = (
        select(EmailAnalysis.id)
        .where(
            EmailAnalysis.thread_id == EmailThread.id,
            EmailAnalysis.organization_id == user.organization_id,
        )
        .order_by(
            EmailAnalysis.analyzed_at.desc(),
            EmailAnalysis.created_at.desc(),
        )
        .limit(1)
        .correlate(EmailThread)
        .scalar_subquery()
    )
    analysis_filters = [
        EmailAnalysis.id == latest_analysis_id,
        EmailAnalysis.thread_id == EmailThread.id,
        EmailAnalysis.organization_id == user.organization_id,
    ]
    if category is not None:
        analysis_filters.append(EmailAnalysis.category == category)
    if urgency is not None:
        analysis_filters.append(EmailAnalysis.urgency == urgency)
    if requires_reply is not None:
        analysis_filters.append(EmailAnalysis.requires_reply == requires_reply)
    if analysis_status is not None:
        analysis_filters.append(EmailAnalysis.processing_status == analysis_status)
    if requires_human_review is not None:
        analysis_filters.append(EmailAnalysis.requires_human_review == requires_human_review)
    if sales_related is not None:
        sales_predicate = EmailAnalysis.category.in_([EmailCategory.SALES_ENQUIRY, EmailCategory.QUOTATION_REQUEST])
        analysis_filters.append(sales_predicate if sales_related else ~sales_predicate)
    if any(value is not None for value in (category, urgency, requires_reply, analysis_status, sales_related, requires_human_review)):
        filters.append(exists(select(EmailAnalysis.id).where(*analysis_filters)))
    total = await db.scalar(select(func.count(EmailThread.id)).where(*filters))
    threads = (
        await db.scalars(
            select(EmailThread)
            .where(*filters)
            .order_by(EmailThread.last_message_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).all()
    items = []
    for thread in threads:
        attachment = await db.scalar(
            select(exists().where(
                EmailMessage.thread_id == thread.id,
                EmailMessage.organization_id == user.organization_id,
                EmailMessage.has_attachments.is_(True),
            ))
        )
        analysis = await db.scalar(
            select(EmailAnalysis).where(
                EmailAnalysis.thread_id == thread.id,
                EmailAnalysis.organization_id == user.organization_id,
            ).order_by(
                EmailAnalysis.analyzed_at.desc(),
                EmailAnalysis.created_at.desc(),
            )
        )
        analysis_summary = None if analysis is None else {
            "category": analysis.category,
            "confidence": analysis.confidence,
            "urgency": analysis.urgency,
            "sentiment": analysis.sentiment,
            "requires_reply": analysis.requires_reply,
            "requires_human_review": analysis.requires_human_review,
            "sales_probability": analysis.sales_probability,
            "processing_status": analysis.processing_status,
            "security_warning": analysis.security_warning,
        }
        items.append(ThreadListItem.model_validate({**thread.__dict__, "has_attachments": bool(attachment), "analysis": analysis_summary}))
    return Page(items=items, total=total or 0, page=page, page_size=page_size)


@router.get("/threads/{thread_id}", response_model=ThreadDetail)
async def get_thread(
    thread_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ThreadDetail:
    thread = await db.scalar(
        select(EmailThread)
        .where(EmailThread.id == thread_id, EmailThread.organization_id == user.organization_id)
        .options(selectinload(EmailThread.messages).selectinload(EmailMessage.attachments))
    )
    if thread is None:
        raise HTTPException(status_code=404, detail="Email thread not found")
    thread.messages.sort(key=lambda item: item.received_at or item.sent_at or item.created_at)
    return ThreadDetail.model_validate(
        {
            **thread.__dict__,
            "messages": thread.messages,
            "has_attachments": any(message.has_attachments for message in thread.messages),
        }
    )


@router.get("/messages/{message_id}", response_model=MessageResponse)
async def get_message(
    message_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> EmailMessage:
    message = await db.scalar(
        select(EmailMessage)
        .where(EmailMessage.id == message_id, EmailMessage.organization_id == user.organization_id)
        .options(selectinload(EmailMessage.attachments))
    )
    if message is None:
        raise HTTPException(status_code=404, detail="Email message not found")
    return message


@router.post("/threads/{thread_id}/draft-reply", response_model=DraftResponse, status_code=201)
async def create_reply_draft(
    thread_id: uuid.UUID,
    payload: DraftCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> EmailDraft:
    account = await connected_account(db, user.organization_id)
    thread = await db.scalar(
        select(EmailThread).where(
            EmailThread.id == thread_id,
            EmailThread.organization_id == user.organization_id,
            EmailThread.email_account_id == account.id,
        )
    )
    if thread is None:
        raise HTTPException(status_code=404, detail="Email thread not found")
    reply_to = await db.scalar(
        select(EmailMessage)
        .where(EmailMessage.thread_id == thread.id, EmailMessage.organization_id == user.organization_id)
        .order_by(func.coalesce(EmailMessage.received_at, EmailMessage.sent_at).desc())
    )
    if reply_to is None:
        raise HTTPException(status_code=409, detail="Thread has no messages")
    recipients = [str(item) for item in (payload.recipient_emails or [])]
    if not recipients and reply_to.sender_email and reply_to.sender_email.lower() != account.email_address.lower():
        recipients = [reply_to.sender_email]
    if not recipients:
        recipients = [item for item in thread.participant_emails if item.lower() != account.email_address.lower()]
    subject = payload.subject or thread.subject
    if subject and not subject.lower().startswith("re:"):
        subject = f"Re: {subject}"
    if not recipients:
        raise HTTPException(status_code=422, detail="At least one recipient is required")
    if not subject.strip():
        raise HTTPException(status_code=422, detail="Subject is required")
    draft = EmailDraft(
        organization_id=user.organization_id,
        email_account_id=account.id,
        thread_id=thread.id,
        reply_to_message_id=reply_to.id,
        recipient_emails=recipients,
        cc_emails=[str(item) for item in payload.cc_emails],
        subject=subject,
        text_body=payload.text_body,
        html_body=payload.html_body,
        status=DraftStatus.DRAFT,
        created_by_user_id=user.id,
    )
    db.add(draft)
    await db.flush()
    add_audit_log(db, user.organization_id, user.id, "email_draft_created", "email_draft", draft.id, {"thread_id": str(thread.id)})
    await db.commit()
    await db.refresh(draft)
    return draft


@router.post("/drafts/{draft_id}/send", response_model=DraftResponse)
async def send_draft(
    draft_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    gmail: GmailService = Depends(get_gmail_service),
) -> EmailDraft:
    draft = await db.scalar(
        select(EmailDraft).where(
            EmailDraft.id == draft_id,
            EmailDraft.organization_id == user.organization_id,
        ).with_for_update()
    )
    if draft is None:
        raise HTTPException(status_code=404, detail="Email draft not found")
    if draft.status == DraftStatus.SENT:
        raise HTTPException(status_code=409, detail="This draft has already been sent")
    if draft.status not in (DraftStatus.DRAFT, DraftStatus.READY, DraftStatus.FAILED):
        raise HTTPException(status_code=409, detail="This draft cannot be sent")
    if not draft.recipient_emails or not draft.subject.strip() or not ((draft.text_body or "").strip() or (draft.html_body or "").strip()):
        raise HTTPException(status_code=422, detail="Recipients, subject, and body are required")
    account = await connected_account(db, user.organization_id)
    thread = await db.scalar(select(EmailThread).where(EmailThread.id == draft.thread_id, EmailThread.organization_id == user.organization_id))
    reply_to = await db.scalar(select(EmailMessage).where(EmailMessage.id == draft.reply_to_message_id, EmailMessage.organization_id == user.organization_id))
    if thread is None or reply_to is None:
        raise HTTPException(status_code=409, detail="Reply context is unavailable")
    references = " ".join(filter(None, [reply_to.references_header, reply_to.internet_message_id]))
    try:
        response = await gmail.send_thread_reply(
            account,
            db,
            thread.provider_thread_id,
            recipients=draft.recipient_emails,
            cc=draft.cc_emails,
            subject=draft.subject,
            text_body=draft.text_body,
            html_body=draft.html_body,
            in_reply_to=reply_to.internet_message_id,
            references=references or None,
        )
        draft.status = DraftStatus.SENT
        draft.sent_by_user_id = user.id
        draft.sent_at = datetime.now(UTC)
        draft.gmail_response_id = response.get("id")
        add_audit_log(db, user.organization_id, user.id, "email_sent", "email_draft", draft.id, {"thread_id": str(thread.id), "gmail_response_id": draft.gmail_response_id})
        await db.commit()
        await db.refresh(draft)
        return draft
    except GmailIntegrationError as error:
        draft.status = DraftStatus.FAILED
        add_audit_log(db, user.organization_id, user.id, "email_send_failed", "email_draft", draft.id, {"thread_id": str(thread.id), "reason": str(error)})
        await db.commit()
        raise HTTPException(status_code=502, detail=str(error)) from error


@router.post("/drafts/{draft_id}/save-to-gmail", response_model=DraftResponse)
async def save_draft_to_gmail(
    draft_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    gmail: GmailService = Depends(get_gmail_service),
) -> EmailDraft:
    draft = await db.scalar(
        select(EmailDraft)
        .where(
            EmailDraft.id == draft_id,
            EmailDraft.organization_id == user.organization_id,
        )
        .with_for_update()
    )
    if draft is None:
        raise HTTPException(status_code=404, detail="Email draft not found")
    if draft.status == DraftStatus.SENT:
        raise HTTPException(status_code=409, detail="Sent email cannot be saved as a draft")
    if draft.status == DraftStatus.CANCELLED:
        raise HTTPException(status_code=409, detail="Cancelled draft cannot be saved to Gmail")
    if draft.gmail_response_id and draft.status == DraftStatus.READY:
        return draft

    account = await connected_account(db, user.organization_id)
    if account.id != draft.email_account_id:
        raise HTTPException(status_code=409, detail="The Gmail account for this draft is unavailable")
    compose_scope = "https://www.googleapis.com/auth/gmail.compose"
    if compose_scope not in account.scopes:
        raise HTTPException(
            status_code=409,
            detail="Reconnect Gmail to grant permission to create Gmail drafts",
        )
    thread = await db.scalar(
        select(EmailThread).where(
            EmailThread.id == draft.thread_id,
            EmailThread.organization_id == user.organization_id,
            EmailThread.email_account_id == account.id,
        )
    )
    reply_to = await db.scalar(
        select(EmailMessage).where(
            EmailMessage.id == draft.reply_to_message_id,
            EmailMessage.organization_id == user.organization_id,
            EmailMessage.thread_id == draft.thread_id,
        )
    )
    if thread is None or reply_to is None:
        raise HTTPException(status_code=409, detail="The original Gmail thread is unavailable")
    references = " ".join(
        filter(None, [reply_to.references_header, reply_to.internet_message_id])
    )
    try:
        response = await gmail.create_draft(
            account,
            db,
            thread_id=thread.provider_thread_id,
            recipients=draft.recipient_emails,
            cc=draft.cc_emails,
            subject=draft.subject,
            text_body=draft.text_body,
            html_body=draft.html_body,
            in_reply_to=reply_to.internet_message_id,
            references=references or None,
        )
        provider_draft_id = response.get("id")
        if not provider_draft_id:
            raise GmailIntegrationError("Gmail did not return a draft identifier")
        draft.gmail_response_id = provider_draft_id
        draft.status = DraftStatus.READY
        add_audit_log(
            db,
            user.organization_id,
            user.id,
            "gmail_draft_created",
            "email_draft",
            draft.id,
            {"thread_id": str(thread.id)},
        )
        await db.commit()
        await db.refresh(draft)
        return draft
    except GmailIntegrationError as error:
        draft.status = DraftStatus.FAILED
        add_audit_log(
            db,
            user.organization_id,
            user.id,
            "gmail_draft_creation_failed",
            "email_draft",
            draft.id,
            {"thread_id": str(draft.thread_id), "error_type": type(error).__name__},
        )
        await db.commit()
        raise HTTPException(status_code=502, detail=str(error)) from error
