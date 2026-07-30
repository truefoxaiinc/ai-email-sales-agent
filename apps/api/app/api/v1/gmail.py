import json
import secrets
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.core.config import get_settings
from app.core.encryption import token_encryption
from app.core.redis import redis_client
from app.db.session import get_db
from app.integrations.gmail import GMAIL_SCOPES, GmailIntegrationError, GmailService
from app.models.email import EmailAccount, EmailAccountStatus
from app.models.user import User
from app.schemas.email import GmailConnectResponse, GmailStatusResponse
from app.services.audit import add_audit_log

router = APIRouter(prefix="/integrations/gmail", tags=["gmail"])
settings = get_settings()


async def get_gmail_service() -> AsyncIterator[GmailService]:
    service = GmailService()
    try:
        yield service
    finally:
        await service.close()


@router.get("/connect", response_model=GmailConnectResponse)
async def connect_gmail(
    user: User = Depends(get_current_user),
    gmail: GmailService = Depends(get_gmail_service),
) -> GmailConnectResponse:
    state = secrets.token_urlsafe(32)
    await redis_client.setex(
        f"gmail_oauth_state:{state}",
        600,
        json.dumps({"user_id": str(user.id), "organization_id": str(user.organization_id)}),
    )
    try:
        return GmailConnectResponse(
            authorization_url=gmail.generate_authorization_url(state)
        )
    except GmailIntegrationError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error


@router.get("/callback")
async def gmail_callback(
    state: str,
    code: str | None = None,
    error: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    gmail: GmailService = Depends(get_gmail_service),
) -> RedirectResponse:
    state_data = await redis_client.getdel(f"gmail_oauth_state:{state}")
    if not state_data:
        raise HTTPException(status_code=400, detail="Invalid or expired OAuth state")
    try:
        identity = json.loads(state_data)
        user_id = uuid.UUID(identity["user_id"])
        organization_id = uuid.UUID(identity["organization_id"])
    except (json.JSONDecodeError, KeyError, TypeError, ValueError):
        raise HTTPException(status_code=400, detail="Invalid OAuth state data") from None
    frontend = str(settings.frontend_url).rstrip("/")
    if error:
        return RedirectResponse(f"{frontend}/settings/email?{urlencode({'error': error})}")
    if not code:
        raise HTTPException(status_code=400, detail="Authorization code is missing")
    connecting_user = await db.scalar(
        select(User).where(
            User.id == user_id,
            User.organization_id == organization_id,
            User.is_active.is_(True),
        )
    )
    if connecting_user is None:
        return RedirectResponse(
            f"{frontend}/settings/email?{urlencode({'error': 'Connecting user is no longer available'})}"
        )

    try:
        tokens = await gmail.exchange_authorization_code(code)
        access_token = tokens.get("access_token")
        if not access_token:
            raise GmailIntegrationError("Google did not return an access token")
        granted_scopes = set(tokens.get("scope", "").split())
        if not set(GMAIL_SCOPES).issubset(granted_scopes):
            raise GmailIntegrationError("Gmail read, draft, and send permissions are required")
        profile = await gmail.get_profile(access_token)
        email_address = profile["emailAddress"].lower()
        account = await db.scalar(
            select(EmailAccount).where(
                EmailAccount.organization_id == organization_id,
                EmailAccount.provider == "gmail",
                EmailAccount.provider_account_id == email_address,
            )
        )
        refresh_token = tokens.get("refresh_token")
        if account is None:
            account = EmailAccount(
                organization_id=organization_id,
                connected_by_user_id=user_id,
                provider="gmail",
                email_address=email_address,
                provider_account_id=email_address,
                encrypted_access_token=token_encryption.encrypt(access_token),
                encrypted_refresh_token=token_encryption.encrypt(refresh_token) if refresh_token else None,
                token_expires_at=datetime.now(UTC) + timedelta(seconds=tokens.get("expires_in", 3600)),
                scopes=sorted(granted_scopes),
                status=EmailAccountStatus.CONNECTED if refresh_token else EmailAccountStatus.NEEDS_RECONNECTION,
            )
            db.add(account)
            await db.flush()
        else:
            account.connected_by_user_id = user_id
            account.email_address = email_address
            account.encrypted_access_token = token_encryption.encrypt(access_token)
            if refresh_token:
                account.encrypted_refresh_token = token_encryption.encrypt(refresh_token)
            account.token_expires_at = datetime.now(UTC) + timedelta(seconds=tokens.get("expires_in", 3600))
            account.scopes = sorted(granted_scopes)
            account.status = (
                EmailAccountStatus.CONNECTED
                if account.encrypted_refresh_token
                else EmailAccountStatus.NEEDS_RECONNECTION
            )
        add_audit_log(db, organization_id, user_id, "gmail_account_connected", "email_account", account.id, {"email_address": email_address})
        await db.commit()
        return RedirectResponse(f"{frontend}/settings/email?connected=true")
    except (GmailIntegrationError, KeyError) as integration_error:
        return RedirectResponse(
            f"{frontend}/settings/email?{urlencode({'error': str(integration_error)})}"
        )


@router.get("/status", response_model=GmailStatusResponse)
async def gmail_status(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> GmailStatusResponse:
    account = await db.scalar(
        select(EmailAccount)
        .where(
            EmailAccount.organization_id == user.organization_id,
            EmailAccount.provider == "gmail",
        )
        .order_by(EmailAccount.updated_at.desc())
    )
    if account is None:
        return GmailStatusResponse(connected=False)
    return GmailStatusResponse(
        connected=account.status == EmailAccountStatus.CONNECTED,
        email_address=account.email_address,
        status=account.status,
        last_synced_at=account.last_synced_at,
        scopes=account.scopes,
    )


@router.post("/disconnect", status_code=204)
async def disconnect_gmail(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    accounts = (
        await db.scalars(
            select(EmailAccount).where(
                EmailAccount.organization_id == user.organization_id,
                EmailAccount.provider == "gmail",
            )
        )
    ).all()
    for account in accounts:
        account.encrypted_access_token = token_encryption.encrypt("")
        account.encrypted_refresh_token = None
        account.token_expires_at = None
        account.status = EmailAccountStatus.DISCONNECTED
        add_audit_log(db, user.organization_id, user.id, "gmail_account_disconnected", "email_account", account.id, {"email_address": account.email_address})
    await db.commit()
