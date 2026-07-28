import logging
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.gmail import GmailService
from app.models.email import (
    EmailAccount,
    EmailAttachment,
    EmailMessage,
    EmailThread,
    MessageDirection,
)
from app.services.audit import add_audit_log
from app.services.email_parser import parse_gmail_message

logger = logging.getLogger(__name__)


async def _synchronize_message(
    db: AsyncSession,
    account: EmailAccount,
    gmail: GmailService,
    provider_message_id: str,
) -> str:
    duplicate = await db.scalar(
        select(EmailMessage.id).where(
            EmailMessage.email_account_id == account.id,
            EmailMessage.provider_message_id == provider_message_id,
        )
    )
    if duplicate:
        return "skipped"
    parsed = parse_gmail_message(
        await gmail.get_message(account, db, provider_message_id)
    )
    thread = await db.scalar(
        select(EmailThread).where(
            EmailThread.email_account_id == account.id,
            EmailThread.provider_thread_id == parsed.provider_thread_id,
        )
    )
    result = "updated"
    if thread is None:
        thread = EmailThread(
            organization_id=account.organization_id,
            email_account_id=account.id,
            provider_thread_id=parsed.provider_thread_id,
            subject=parsed.subject,
            participant_emails=[],
            last_message_at=parsed.received_at,
            snippet=parsed.snippet,
            unread=parsed.unread,
        )
        db.add(thread)
        await db.flush()
        result = "created"
    participants = set(thread.participant_emails)
    participants.update(parsed.recipient_emails)
    participants.update(parsed.cc_emails)
    if parsed.sender_email:
        participants.add(parsed.sender_email)
    thread.participant_emails = sorted(participants)
    thread.subject = parsed.subject or thread.subject
    current_last = thread.last_message_at
    if current_last.tzinfo is None:
        current_last = current_last.replace(tzinfo=UTC)
    parsed_received = parsed.received_at
    if parsed_received.tzinfo is None:
        parsed_received = parsed_received.replace(tzinfo=UTC)
    thread.last_message_at = max(current_last, parsed_received)
    thread.snippet = parsed.snippet
    thread.unread = thread.unread or parsed.unread
    incoming = (parsed.sender_email or "").lower() != account.email_address.lower()
    email_message = EmailMessage(
        organization_id=account.organization_id,
        email_account_id=account.id,
        thread_id=thread.id,
        provider_message_id=parsed.provider_message_id,
        provider_thread_id=parsed.provider_thread_id,
        internet_message_id=parsed.internet_message_id,
        in_reply_to=parsed.in_reply_to,
        references_header=parsed.references_header,
        sender_name=parsed.sender_name,
        sender_email=parsed.sender_email,
        recipient_emails=parsed.recipient_emails,
        cc_emails=parsed.cc_emails,
        subject=parsed.subject,
        text_body=parsed.text_body,
        html_body=parsed.html_body,
        received_at=parsed.received_at if incoming else None,
        sent_at=parsed.received_at if not incoming else None,
        direction=MessageDirection.INCOMING if incoming else MessageDirection.OUTGOING,
        unread=parsed.unread,
        has_attachments=bool(parsed.attachments),
        raw_headers=parsed.raw_headers,
    )
    db.add(email_message)
    await db.flush()
    db.add_all(
        [
            EmailAttachment(
                organization_id=account.organization_id,
                email_message_id=email_message.id,
                provider_attachment_id=item.provider_attachment_id,
                filename=item.filename,
                mime_type=item.mime_type,
                size_bytes=item.size_bytes,
            )
            for item in parsed.attachments
        ]
    )
    return result


async def synchronize_inbox(
    db: AsyncSession,
    account: EmailAccount,
    user_id,
    gmail: GmailService,
) -> dict[str, int]:
    stats = {"fetched": 0, "created": 0, "updated": 0, "skipped": 0, "failed": 0}
    message_refs = await gmail.list_inbox_messages(account, db)
    stats["fetched"] = len(message_refs)
    for ref in message_refs:
        try:
            async with db.begin_nested():
                result = await _synchronize_message(db, account, gmail, ref["id"])
            stats[result] += 1
        except Exception:
            stats["failed"] += 1
            logger.exception(
                "Message synchronization failed",
                extra={"account_id": str(account.id), "message_id": ref.get("id")},
            )
    account.last_synced_at = datetime.now(UTC)
    add_audit_log(
        db,
        account.organization_id,
        user_id,
        "inbox_synchronized",
        "email_account",
        account.id,
        stats,
    )
    await db.commit()
    return stats
