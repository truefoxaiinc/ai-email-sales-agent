import json
import uuid

import bleach
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.integrations.ai import AIProvider
from app.models.ai import AIReplyDraft, ApprovalStatus, EmailAnalysis, GenerationStatus, ProcessingStatus, ReplyTone
from app.models.email import EmailMessage, EmailThread, MessageDirection
from app.models.organization import Organization
from app.models.customer import Customer
from app.services.ai_analysis import add_usage, message_text
from app.services.ai_safety import clean_email_content, redact_sensitive_data, strip_suspicious_instructions
from app.services.audit import add_audit_log
from app.services.prompt_service import reply_prompt

settings = get_settings()
ALLOWED_HTML = ["p", "br", "strong", "em", "ul", "ol", "li", "blockquote"]


async def latest_incoming(db: AsyncSession, organization_id: uuid.UUID, thread_id: uuid.UUID) -> EmailMessage | None:
    return await db.scalar(
        select(EmailMessage).where(
            EmailMessage.organization_id == organization_id,
            EmailMessage.thread_id == thread_id,
            EmailMessage.direction == MessageDirection.INCOMING,
        ).order_by(func.coalesce(EmailMessage.received_at, EmailMessage.created_at).desc()).with_for_update()
    )


async def generate_ai_reply(
    db: AsyncSession,
    thread: EmailThread,
    analysis: EmailAnalysis,
    user_id: uuid.UUID,
    provider: AIProvider,
    tone: ReplyTone,
    language: str | None,
    instructions: str | None,
    source_draft: AIReplyDraft | None = None,
) -> AIReplyDraft:
    reply_to = await latest_incoming(db, thread.organization_id, thread.id)
    if not reply_to:
        raise ValueError("Thread has no incoming message")
    organization = await db.scalar(select(Organization).where(Organization.id == thread.organization_id))
    customer = (
        await db.scalar(select(Customer).where(
            Customer.id == analysis.detected_customer_id,
            Customer.organization_id == thread.organization_id,
        ))
        if analysis.detected_customer_id else None
    )
    history = (
        await db.scalars(
            select(EmailMessage).where(
                EmailMessage.organization_id == thread.organization_id,
                EmailMessage.thread_id == thread.id,
            ).order_by(func.coalesce(EmailMessage.received_at, EmailMessage.sent_at).desc()).limit(6)
        )
    ).all()
    revision = source_draft is not None
    prompt_version, system_prompt = reply_prompt(revision)
    clean_message = strip_suspicious_instructions(clean_email_content(message_text(reply_to)))
    context = {
        "organization_name": organization.name if organization else "Our team",
        "sender_name": reply_to.sender_name,
        "sender_email": reply_to.sender_email,
        "subject": thread.subject,
        "message": clean_message,
        "classification": analysis.category.value if analysis.category else "unknown",
        "summary": analysis.summary,
        "requested_actions": analysis.requested_actions,
        "matched_customer": customer.company_name if customer else None,
        "thread_history": [
            {
                "direction": item.direction.value,
                "sender": item.sender_name or item.sender_email,
                "content": strip_suspicious_instructions(clean_email_content(message_text(item), 2000)),
            }
            for item in reversed(history)
        ],
        "tone": tone.value,
        "language": language or analysis.language or "English",
        "user_instructions": instructions,
    }
    if source_draft:
        context["current_draft"] = {"subject": source_draft.subject, "text_body": source_draft.text_body}
    content = json.dumps(context, ensure_ascii=False)
    if settings.ai_redact_sensitive_data:
        content = redact_sensitive_data(content)
    operation = "revise_reply" if revision else "generate_reply"
    result = (
        await provider.revise_reply(system_prompt, content)
        if revision else await provider.generate_reply(system_prompt, content)
    )
    reply = result.data
    subject = reply.subject if reply.subject.lower().startswith("re:") else f"Re: {reply.subject}"
    draft = AIReplyDraft(
        organization_id=thread.organization_id,
        email_account_id=thread.email_account_id,
        thread_id=thread.id,
        reply_to_message_id=reply_to.id,
        email_analysis_id=analysis.id,
        recipient_emails=[reply_to.sender_email] if reply_to.sender_email else [],
        cc_emails=[],
        subject=subject,
        text_body=reply.text_body,
        html_body=bleach.clean(reply.html_body, tags=ALLOWED_HTML, attributes={}, strip=True),
        tone=tone,
        language=language or analysis.language or "English",
        model_provider=provider.provider_name,
        model_name=provider.model_name,
        prompt_version=prompt_version,
        generation_status=GenerationStatus.COMPLETED,
        approval_status=ApprovalStatus.PENDING_REVIEW,
        generated_by_ai=True,
    )
    db.add(draft)
    await db.flush()
    add_usage(db, thread.organization_id, user_id, operation, provider, result.input_tokens, result.output_tokens, True)
    add_audit_log(db, thread.organization_id, user_id, "ai_reply_regenerated" if revision else "ai_reply_generated", "ai_reply_draft", draft.id, {"thread_id": str(thread.id), "tone": tone.value})
    await db.commit()
    await db.refresh(draft)
    return draft
