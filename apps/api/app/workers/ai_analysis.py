import uuid
import asyncio
import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.session import AsyncSessionFactory
from app.integrations.ai import create_ai_provider
from app.integrations.gmail import GmailService
from app.models.ai import AIReplyDraft, EmailAnalysis, EmailCategory, ProcessingStatus, ReplyTone
from app.models.email import EmailAccount, EmailAccountStatus, EmailMessage, EmailThread
from app.services.ai_analysis import analyze_message
from app.services.ai_replies import generate_ai_reply
from app.services.audit import add_audit_log

settings = get_settings()
logger = logging.getLogger(__name__)

AUTO_DRAFT_CATEGORIES = frozenset({
    EmailCategory.SALES_ENQUIRY,
    EmailCategory.QUOTATION_REQUEST,
    EmailCategory.PRODUCT_ENQUIRY,
    EmailCategory.SERVICE_ENQUIRY,
    EmailCategory.PRICING_ENQUIRY,
    EmailCategory.BULK_ORDER_ENQUIRY,
    EmailCategory.RENEWAL_ENQUIRY,
    EmailCategory.CUSTOMER_SUPPORT,
    EmailCategory.ORDER_STATUS,
    EmailCategory.COMPLAINT,
    EmailCategory.PAYMENT_RELATED,
    EmailCategory.MEETING_REQUEST,
    EmailCategory.PARTNERSHIP,
    EmailCategory.VENDOR_EMAIL,
    EmailCategory.GENERAL_BUSINESS,
})


def should_create_automatic_gmail_draft(
    analysis: EmailAnalysis,
    message: EmailMessage,
) -> bool:
    return bool(
        analysis.processing_status == ProcessingStatus.COMPLETED
        and analysis.requires_reply
        and not analysis.requires_human_review
        and analysis.category in AUTO_DRAFT_CATEGORIES
        and message.sender_email
    )


async def save_automatic_gmail_draft(
    db: AsyncSession,
    gmail: GmailService,
    account: EmailAccount,
    thread: EmailThread,
    message: EmailMessage,
    analysis: EmailAnalysis,
    draft: AIReplyDraft,
    user_id: uuid.UUID,
) -> None:
    if draft.gmail_response_id:
        return
    response = await gmail.create_draft(
        account,
        db,
        thread_id=thread.provider_thread_id,
        recipients=draft.recipient_emails,
        cc=draft.cc_emails,
        subject=draft.subject,
        text_body=draft.text_body,
        html_body=draft.html_body,
        in_reply_to=message.internet_message_id,
        references=message.references_header or message.internet_message_id,
    )
    provider_draft_id = response.get("id")
    if not provider_draft_id:
        raise RuntimeError("Gmail did not return a draft identifier")
    draft.gmail_response_id = provider_draft_id
    add_audit_log(
        db,
        draft.organization_id,
        user_id,
        "automatic_gmail_draft_created",
        "ai_reply_draft",
        draft.id,
        {
            "thread_id": str(thread.id),
            "category": analysis.category.value if analysis.category else "unknown",
        },
    )
    await db.commit()


async def analyze_incoming_message_task(message_id: uuid.UUID, organization_id: uuid.UUID, user_id: uuid.UUID) -> None:
    provider = create_ai_provider()
    gmail = GmailService()
    try:
        for attempt in range(3):
            try:
                async with AsyncSessionFactory() as db:
                    message = await db.scalar(select(EmailMessage).where(EmailMessage.id == message_id, EmailMessage.organization_id == organization_id))
                    if not message:
                        return
                    analysis = await analyze_message(db, message, user_id, provider)
                    if settings.auto_generate_reply_drafts and should_create_automatic_gmail_draft(analysis, message):
                        existing = await db.scalar(
                            select(AIReplyDraft).where(
                                AIReplyDraft.organization_id == organization_id,
                                AIReplyDraft.email_analysis_id == analysis.id,
                            )
                        )
                        thread = await db.scalar(select(EmailThread).where(EmailThread.id == message.thread_id, EmailThread.organization_id == organization_id))
                        account = await db.scalar(select(EmailAccount).where(
                            EmailAccount.id == message.email_account_id,
                            EmailAccount.organization_id == organization_id,
                            EmailAccount.status == EmailAccountStatus.CONNECTED,
                        ))
                        if thread and account:
                            draft = existing or await generate_ai_reply(
                                db, thread, analysis, user_id, provider,
                                ReplyTone.PROFESSIONAL, analysis.language, None,
                            )
                            await save_automatic_gmail_draft(
                                db, gmail, account, thread, message, analysis, draft, user_id,
                            )
                return
            except Exception:
                logger.exception(
                    "AI background analysis attempt failed",
                    extra={"message_id": str(message_id), "attempt": attempt + 1},
                )
                if attempt == 2:
                    raise
                await asyncio.sleep(2**attempt)
    finally:
        await provider.close()
        await gmail.close()
