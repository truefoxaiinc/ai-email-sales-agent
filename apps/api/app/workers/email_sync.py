"""Idempotent background synchronization boundary with bounded retries."""

import asyncio
import logging
from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.gmail import GmailService
from app.models.email import EmailAccount
from app.services.email_sync import synchronize_inbox

logger = logging.getLogger(__name__)


async def run_email_sync_job(
    db: AsyncSession,
    account: EmailAccount,
    user_id,
    max_attempts: int = 3,
) -> dict[str, int]:
    service = GmailService()
    try:
        for attempt in range(max_attempts):
            try:
                return await synchronize_inbox(db, account, user_id, service)
            except Exception:
                await db.rollback()
                logger.exception(
                    "Background Gmail synchronization attempt failed",
                    extra={"account_id": str(account.id), "attempt": attempt + 1},
                )
                if attempt + 1 >= max_attempts:
                    raise
                await asyncio.sleep(2**attempt)
    finally:
        await service.close()
