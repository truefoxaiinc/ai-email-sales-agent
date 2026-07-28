import uuid

from sqlalchemy import select

from app.core.config import get_settings
from app.db.session import AsyncSessionFactory
from app.integrations.ai import create_ai_provider
from app.models.ai import ProcessingStatus, ReplyTone
from app.models.email import EmailMessage, EmailThread
from app.services.ai_analysis import analyze_message
from app.services.ai_replies import generate_ai_reply

settings = get_settings()


async def analyze_incoming_message_task(message_id: uuid.UUID, organization_id: uuid.UUID, user_id: uuid.UUID) -> None:
    provider = create_ai_provider()
    try:
        async with AsyncSessionFactory() as db:
            message = await db.scalar(select(EmailMessage).where(EmailMessage.id == message_id, EmailMessage.organization_id == organization_id))
            if not message:
                return
            analysis = await analyze_message(db, message, user_id, provider)
            if settings.auto_generate_reply_drafts and analysis.processing_status == ProcessingStatus.COMPLETED and analysis.requires_reply:
                thread = await db.scalar(select(EmailThread).where(EmailThread.id == message.thread_id, EmailThread.organization_id == organization_id))
                if thread:
                    await generate_ai_reply(db, thread, analysis, user_id, provider, ReplyTone.PROFESSIONAL, analysis.language, None)
    finally:
        await provider.close()
