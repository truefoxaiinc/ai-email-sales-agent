"""Background synchronization boundary.

Manual API synchronization calls the same service today. A future task queue can
invoke this function without changing Gmail or persistence code.
"""

from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.gmail import GmailService
from app.models.email import EmailAccount
from app.services.email_sync import synchronize_inbox


async def run_email_sync_job(db: AsyncSession, account: EmailAccount, user_id) -> dict[str, int]:
    return await synchronize_inbox(db, account, user_id, GmailService())
