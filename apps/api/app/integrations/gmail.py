import base64
import logging
from datetime import UTC, datetime, timedelta
from email.message import EmailMessage as MimeMessage
from typing import Any
from urllib.parse import urlencode

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.encryption import TokenEncryptionService, token_encryption
from app.models.email import EmailAccount, EmailAccountStatus

logger = logging.getLogger(__name__)
settings = get_settings()

GMAIL_SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/gmail.compose",
]
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
API_URL = "https://gmail.googleapis.com/gmail/v1/users/me"


class GmailIntegrationError(RuntimeError):
    pass


class GmailService:
    def __init__(
        self,
        client: httpx.AsyncClient | None = None,
        encryption: TokenEncryptionService = token_encryption,
    ) -> None:
        self._owns_client = client is None
        self.client = client or httpx.AsyncClient(timeout=30)
        self.encryption = encryption

    async def close(self) -> None:
        if self._owns_client:
            await self.client.aclose()

    def generate_authorization_url(self, state: str) -> str:
        if not settings.gmail_client_id or not settings.gmail_client_secret.get_secret_value():
            raise GmailIntegrationError("Gmail OAuth is not configured")
        return f"{AUTH_URL}?{urlencode({
            'client_id': settings.gmail_client_id,
            'redirect_uri': str(settings.gmail_redirect_uri),
            'response_type': 'code',
            'scope': ' '.join(GMAIL_SCOPES),
            'access_type': 'offline',
            'prompt': 'consent',
            'include_granted_scopes': 'true',
            'state': state,
        })}"

    async def exchange_authorization_code(self, code: str) -> dict[str, Any]:
        response = await self.client.post(
            TOKEN_URL,
            data={
                "code": code,
                "client_id": settings.gmail_client_id,
                "client_secret": settings.gmail_client_secret.get_secret_value(),
                "redirect_uri": str(settings.gmail_redirect_uri),
                "grant_type": "authorization_code",
            },
        )
        if response.is_error:
            logger.warning("Gmail authorization-code exchange failed", extra={"status": response.status_code})
            raise GmailIntegrationError("Unable to connect Gmail")
        return response.json()

    async def refresh_access_token(
        self, account: EmailAccount, db: AsyncSession
    ) -> str:
        if not account.encrypted_refresh_token:
            account.status = EmailAccountStatus.NEEDS_RECONNECTION
            await db.flush()
            raise GmailIntegrationError("Gmail must be reconnected")
        refresh_token = self.encryption.decrypt(account.encrypted_refresh_token)
        response = await self.client.post(
            TOKEN_URL,
            data={
                "refresh_token": refresh_token,
                "client_id": settings.gmail_client_id,
                "client_secret": settings.gmail_client_secret.get_secret_value(),
                "grant_type": "refresh_token",
            },
        )
        if response.is_error:
            account.status = EmailAccountStatus.NEEDS_RECONNECTION
            await db.flush()
            logger.warning("Gmail token refresh failed", extra={"account_id": str(account.id)})
            raise GmailIntegrationError("Gmail authorization expired; reconnect the account")
        tokens = response.json()
        account.encrypted_access_token = self.encryption.encrypt(tokens["access_token"])
        account.token_expires_at = datetime.now(UTC) + timedelta(seconds=tokens.get("expires_in", 3600))
        account.status = EmailAccountStatus.CONNECTED
        await db.flush()
        return tokens["access_token"]

    async def _access_token(self, account: EmailAccount, db: AsyncSession) -> str:
        expires = account.token_expires_at
        if expires is not None and expires.tzinfo is None:
            expires = expires.replace(tzinfo=UTC)
        if expires is None or expires <= datetime.now(UTC) + timedelta(seconds=60):
            return await self.refresh_access_token(account, db)
        return self.encryption.decrypt(account.encrypted_access_token)

    async def _request(
        self,
        method: str,
        path: str,
        account: EmailAccount,
        db: AsyncSession,
        **kwargs: Any,
    ) -> dict[str, Any]:
        token = await self._access_token(account, db)
        response = await self.client.request(
            method,
            f"{API_URL}{path}",
            headers={"Authorization": f"Bearer {token}"},
            **kwargs,
        )
        if response.status_code == 401:
            token = await self.refresh_access_token(account, db)
            response = await self.client.request(
                method,
                f"{API_URL}{path}",
                headers={"Authorization": f"Bearer {token}"},
                **kwargs,
            )
        if response.is_error:
            logger.warning(
                "Gmail API request failed",
                extra={"status": response.status_code, "path": path, "account_id": str(account.id)},
            )
            raise GmailIntegrationError("Gmail request failed")
        return response.json()

    async def get_profile(self, access_token: str) -> dict[str, Any]:
        response = await self.client.get(
            f"{API_URL}/profile", headers={"Authorization": f"Bearer {access_token}"}
        )
        if response.is_error:
            raise GmailIntegrationError("Unable to read Gmail profile")
        return response.json()

    async def list_message_changes(self, account: EmailAccount, db: AsyncSession, history_id: str) -> dict[str, Any]:
        return await self._request("GET", "/history", account, db, params={"startHistoryId": history_id, "historyTypes": "messageAdded"})

    async def list_inbox_messages(self, account: EmailAccount, db: AsyncSession, max_results: int = 100) -> list[dict[str, str]]:
        data = await self._request("GET", "/messages", account, db, params={"labelIds": "INBOX", "maxResults": max_results})
        return data.get("messages", [])

    async def get_message(self, account: EmailAccount, db: AsyncSession, message_id: str) -> dict[str, Any]:
        return await self._request("GET", f"/messages/{message_id}", account, db, params={"format": "full"})

    async def get_thread(self, account: EmailAccount, db: AsyncSession, thread_id: str) -> dict[str, Any]:
        return await self._request("GET", f"/threads/{thread_id}", account, db, params={"format": "full"})

    async def download_attachment(self, account: EmailAccount, db: AsyncSession, message_id: str, attachment_id: str) -> bytes:
        data = await self._request("GET", f"/messages/{message_id}/attachments/{attachment_id}", account, db)
        return base64.urlsafe_b64decode(data.get("data", "") + "===")

    @staticmethod
    def _raw_message(
        recipients: list[str],
        cc: list[str],
        subject: str,
        text_body: str | None,
        html_body: str | None,
        in_reply_to: str | None = None,
        references: str | None = None,
        attachments: list[tuple[str, str, bytes]] | None = None,
    ) -> str:
        message = MimeMessage()
        message["To"] = ", ".join(recipients)
        if cc:
            message["Cc"] = ", ".join(cc)
        message["Subject"] = subject
        if in_reply_to:
            message["In-Reply-To"] = in_reply_to
        if references:
            message["References"] = references
        message.set_content(text_body or "")
        if html_body:
            message.add_alternative(html_body, subtype="html")
        for filename, mime_type, content in attachments or []:
            main_type, sub_type = (mime_type.split("/", 1) + ["octet-stream"])[:2]
            message.add_attachment(content, maintype=main_type, subtype=sub_type, filename=filename)
        return base64.urlsafe_b64encode(message.as_bytes()).decode().rstrip("=")

    async def create_draft(self, account: EmailAccount, db: AsyncSession, **message: Any) -> dict[str, Any]:
        provider_thread_id = message.pop("thread_id", None)
        raw = self._raw_message(**message)
        payload: dict[str, Any] = {"message": {"raw": raw}}
        if provider_thread_id:
            payload["message"]["threadId"] = provider_thread_id
        return await self._request("POST", "/drafts", account, db, json=payload)

    async def send_message(self, account: EmailAccount, db: AsyncSession, thread_id: str | None = None, **message: Any) -> dict[str, Any]:
        raw = self._raw_message(**message)
        payload: dict[str, Any] = {"raw": raw}
        if thread_id:
            payload["threadId"] = thread_id
        return await self._request("POST", "/messages/send", account, db, json=payload)

    async def send_thread_reply(self, account: EmailAccount, db: AsyncSession, provider_thread_id: str, **message: Any) -> dict[str, Any]:
        return await self.send_message(account, db, thread_id=provider_thread_id, **message)
