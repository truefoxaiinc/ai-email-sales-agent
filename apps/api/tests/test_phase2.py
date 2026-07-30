import asyncio
import base64
import json
import uuid
from unittest.mock import AsyncMock
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.api.v1.gmail import get_gmail_service
from app.core.encryption import TokenEncryptionService, token_encryption
from app.integrations.gmail import GmailIntegrationError, GmailService
from app.main import app
from app.models.email import (
    DraftStatus,
    EmailAccount,
    EmailAccountStatus,
    EmailMessage,
    EmailThread,
    MessageDirection,
)
from app.services.email_parser import parse_gmail_message
from conftest import TestSession


def encoded(value: str) -> str:
    return base64.urlsafe_b64encode(value.encode()).decode().rstrip("=")


def gmail_message(
    message_id: str = "m-1",
    thread_id: str = "t-1",
    mime_type: str = "text/plain",
    data: str = "Hello",
    parts: list[dict] | None = None,
) -> dict:
    payload = {
        "mimeType": mime_type,
        "headers": [
            {"name": "From", "value": "Pat Buyer <pat@example.com>"},
            {"name": "To", "value": "sales@example.com"},
            {"name": "Cc", "value": "manager@example.com"},
            {"name": "Subject", "value": "Pump enquiry"},
            {"name": "Message-ID", "value": f"<{message_id}@example.com>"},
            {"name": "In-Reply-To", "value": "<previous@example.com>"},
            {"name": "References", "value": "<root@example.com>"},
        ],
        "body": {"data": encoded(data)} if parts is None else {},
    }
    if parts is not None:
        payload["parts"] = parts
    return {
        "id": message_id,
        "threadId": thread_id,
        "internalDate": "1772400000000",
        "labelIds": ["INBOX", "UNREAD"],
        "snippet": "Pump enquiry snippet",
        "payload": payload,
    }


class FakeRedis:
    def __init__(self, value: str | None) -> None:
        self.value = value

    async def getdel(self, key: str) -> str | None:
        value, self.value = self.value, None
        return value

    async def setex(self, key: str, ttl: int, value: str) -> None:
        self.value = value


class FakeGmail:
    def __init__(self, messages: list[dict] | None = None) -> None:
        self.messages = messages or []
        self.sent: list[dict] = []
        self.drafts: list[dict] = []

    def generate_authorization_url(self, state: str) -> str:
        return f"https://accounts.example/authorize?state={state}"

    async def exchange_authorization_code(self, code: str) -> dict:
        return {
            "access_token": "access-secret",
            "refresh_token": "refresh-secret",
            "expires_in": 3600,
            "scope": (
                "https://www.googleapis.com/auth/gmail.readonly "
                "https://www.googleapis.com/auth/gmail.send "
                "https://www.googleapis.com/auth/gmail.compose"
            ),
        }

    async def get_profile(self, access_token: str) -> dict:
        return {"emailAddress": "sales@example.com"}

    async def list_inbox_messages(self, account, db, max_results: int = 100) -> list[dict]:
        return [{"id": item["id"]} for item in self.messages]

    async def get_message(self, account, db, message_id: str) -> dict:
        return next(item for item in self.messages if item["id"] == message_id)

    async def send_thread_reply(self, account, db, provider_thread_id: str, **message) -> dict:
        self.sent.append({"thread_id": provider_thread_id, **message})
        return {"id": "gmail-sent-1", "threadId": provider_thread_id}

    async def create_draft(self, account, db, **message) -> dict:
        self.drafts.append(message)
        return {"id": "gmail-draft-1", "message": {"threadId": message.get("thread_id")}}


async def insert_email_context(admin_session: dict, include_message: bool = True) -> tuple[uuid.UUID, uuid.UUID | None]:
    body = admin_session["body"]
    organization_id = uuid.UUID(body["user"]["organization_id"])
    user_id = uuid.UUID(body["user"]["id"])
    async with TestSession() as db:
        account = EmailAccount(
            organization_id=organization_id,
            connected_by_user_id=user_id,
            provider="gmail",
            email_address="sales@example.com",
            provider_account_id="sales@example.com",
            encrypted_access_token=token_encryption.encrypt("access"),
            encrypted_refresh_token=token_encryption.encrypt("refresh"),
            token_expires_at=datetime.now(UTC) + timedelta(hours=1),
            scopes=[
                "https://www.googleapis.com/auth/gmail.readonly",
                "https://www.googleapis.com/auth/gmail.send",
                "https://www.googleapis.com/auth/gmail.compose",
            ],
            status=EmailAccountStatus.CONNECTED,
        )
        db.add(account)
        await db.flush()
        if not include_message:
            await db.commit()
            return account.id, None
        thread = EmailThread(
            organization_id=organization_id,
            email_account_id=account.id,
            provider_thread_id="provider-thread-1",
            subject="Pump enquiry",
            participant_emails=["pat@example.com", "sales@example.com"],
            last_message_at=datetime.now(UTC),
            snippet="Please quote",
            unread=True,
        )
        db.add(thread)
        await db.flush()
        message = EmailMessage(
            organization_id=organization_id,
            email_account_id=account.id,
            thread_id=thread.id,
            provider_message_id="provider-message-1",
            provider_thread_id=thread.provider_thread_id,
            internet_message_id="<provider-message-1@example.com>",
            in_reply_to=None,
            references_header="<root@example.com>",
            sender_name="Pat Buyer",
            sender_email="pat@example.com",
            recipient_emails=["sales@example.com"],
            cc_emails=[],
            subject=thread.subject,
            text_body="Please quote",
            html_body=None,
            received_at=datetime.now(UTC),
            direction=MessageDirection.INCOMING,
            unread=True,
            has_attachments=False,
            raw_headers={},
        )
        db.add(message)
        await db.commit()
        return thread.id, message.id


def test_token_encryption_round_trip() -> None:
    service = TokenEncryptionService("MDEyMzQ1Njc4OWFiY2RlZjAxMjM0NTY3ODlhYmNkZWY=")
    encrypted = service.encrypt("sensitive-token")
    assert encrypted != "sensitive-token"
    assert service.decrypt(encrypted) == "sensitive-token"


def test_plain_text_html_and_multipart_parsing() -> None:
    plain = parse_gmail_message(gmail_message(data="Plain body"))
    assert plain.text_body == "Plain body"
    assert plain.sender_name == "Pat Buyer"
    assert plain.sender_email == "pat@example.com"
    html = parse_gmail_message(
        gmail_message(
            mime_type="text/html",
            data='<p onclick="alert(1)">Hello</p><script>alert(1)</script>'
            '<a href="javascript:alert(2)">bad</a>',
        )
    )
    assert "<p>Hello</p>" in (html.html_body or "")
    assert "<script>" not in (html.html_body or "")
    assert "onclick" not in (html.html_body or "")
    assert "javascript:" not in (html.html_body or "")
    multipart = parse_gmail_message(
        gmail_message(
            mime_type="multipart/mixed",
            parts=[
                {"mimeType": "multipart/alternative", "body": {}, "parts": [
                    {"mimeType": "text/plain", "body": {"data": encoded("Nested plain")}},
                    {"mimeType": "text/html", "body": {"data": encoded("<b>Nested HTML</b>")}},
                ]},
                {"mimeType": "application/pdf", "filename": "quote.pdf", "body": {"attachmentId": "a-1", "size": 123}},
            ],
        )
    )
    assert multipart.text_body == "Nested plain"
    assert len(multipart.attachments) == 1


def test_attachment_metadata_is_safe_for_storage_and_download_headers() -> None:
    parsed = parse_gmail_message(
        gmail_message(
            mime_type="multipart/mixed",
            parts=[
                {
                    "mimeType": 'text/html\r\nContent-Disposition: attachment',
                    "filename": '..\\..\\invoice.pdf"\r\nX-Injected: yes',
                    "body": {"attachmentId": "a-unsafe", "size": 42},
                }
            ],
        )
    )
    attachment = parsed.attachments[0]
    assert "/" not in attachment.filename
    assert "\\" not in attachment.filename
    assert "\r" not in attachment.filename
    assert "\n" not in attachment.filename
    assert attachment.mime_type == "application/octet-stream"


def test_oauth_state_validation(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    from app.api.v1 import gmail as gmail_module

    monkeypatch.setattr(gmail_module, "redis_client", FakeRedis(None))
    response = client.get(
        "/api/v1/integrations/gmail/callback?state=invalid&code=code",
        follow_redirects=False,
    )
    assert response.status_code == 400


def test_gmail_callback_handling(client: TestClient, admin_session: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    from app.api.v1 import gmail as gmail_module

    user = admin_session["body"]["user"]
    state_data = json.dumps(
        {"user_id": user["id"], "organization_id": user["organization_id"]}
    )
    monkeypatch.setattr(gmail_module, "redis_client", FakeRedis(state_data))
    app.dependency_overrides[get_gmail_service] = lambda: FakeGmail()
    response = client.get(
        "/api/v1/integrations/gmail/callback?state=valid&code=code",
        follow_redirects=False,
    )
    assert response.status_code == 307
    assert "connected=true" in response.headers["location"]
    status = client.get(
        "/api/v1/integrations/gmail/status", headers=admin_session["headers"]
    )
    assert status.json()["email_address"] == "sales@example.com"


@pytest.mark.asyncio
async def test_refresh_token_failure_marks_reconnection(admin_session: dict) -> None:
    _, _ = await insert_email_context(admin_session, include_message=False)
    async with TestSession() as db:
        account = await db.scalar(select(EmailAccount))
        assert account is not None

        async def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(400, json={"error": "invalid_grant"})

        service = GmailService(httpx.AsyncClient(transport=httpx.MockTransport(handler)))
        original_flush = db.flush
        db.flush = AsyncMock(wraps=original_flush)  # type: ignore[method-assign]
        db.commit = AsyncMock(wraps=db.commit)  # type: ignore[method-assign]
        with pytest.raises(GmailIntegrationError):
            await service.refresh_access_token(account, db)
        db.flush.assert_awaited()  # type: ignore[union-attr]
        db.commit.assert_not_awaited()  # type: ignore[union-attr]
        await db.refresh(account)
        assert account.status == EmailAccountStatus.NEEDS_RECONNECTION


def test_duplicate_synchronization(client: TestClient, admin_session: dict) -> None:
    asyncio.run(insert_email_context(admin_session, include_message=False))
    fake = FakeGmail([gmail_message()])
    app.dependency_overrides[get_gmail_service] = lambda: fake
    first = client.post("/api/v1/email/sync", headers=admin_session["headers"])
    second = client.post("/api/v1/email/sync", headers=admin_session["headers"])
    assert first.status_code == 200
    assert first.json()["created"] == 1
    assert second.json()["skipped"] == 1


def test_synchronization_accepts_long_gmail_attachment_metadata(
    client: TestClient, admin_session: dict
) -> None:
    asyncio.run(insert_email_context(admin_session, include_message=False))
    message = gmail_message(
        message_id="long-attachment",
        mime_type="multipart/mixed",
        parts=[
            {
                "mimeType": "application/" + ("vnd.long." * 40),
                "filename": "technical-specification.pdf",
                "body": {"attachmentId": "opaque-" + ("a" * 500), "size": 123},
            }
        ],
    )
    app.dependency_overrides[get_gmail_service] = lambda: FakeGmail([message])
    result = client.post("/api/v1/email/sync", headers=admin_session["headers"])
    assert result.status_code == 200
    assert result.json()["created"] == 1
    assert result.json()["failed"] == 0


def test_synchronization_isolates_malformed_message(
    client: TestClient, admin_session: dict
) -> None:
    asyncio.run(insert_email_context(admin_session, include_message=False))

    class PartiallyMalformedGmail(FakeGmail):
        async def list_inbox_messages(self, account, db, max_results: int = 100) -> list[dict]:
            return [{}, {"id": "valid-message"}]

        async def get_message(self, account, db, message_id: str) -> dict:
            return gmail_message(message_id=message_id)

    app.dependency_overrides[get_gmail_service] = lambda: PartiallyMalformedGmail()
    result = client.post("/api/v1/email/sync", headers=admin_session["headers"])
    assert result.status_code == 200
    assert result.json()["failed"] == 1
    assert result.json()["created"] == 1


def test_draft_reply_headers_double_send_and_unauthorized(
    client: TestClient, admin_session: dict
) -> None:
    thread_id, _ = asyncio.run(insert_email_context(admin_session))
    fake = FakeGmail()
    app.dependency_overrides[get_gmail_service] = lambda: fake
    created = client.post(
        f"/api/v1/email/threads/{thread_id}/draft-reply",
        headers=admin_session["headers"],
        json={"text_body": "Manual reply"},
    )
    assert created.status_code == 201
    draft_id = created.json()["id"]
    assert client.post(f"/api/v1/email/drafts/{draft_id}/send").status_code == 401
    sent = client.post(
        f"/api/v1/email/drafts/{draft_id}/send", headers=admin_session["headers"]
    )
    assert sent.status_code == 200
    assert sent.json()["status"] == DraftStatus.SENT.value
    assert fake.sent[0]["thread_id"] == "provider-thread-1"
    assert fake.sent[0]["in_reply_to"] == "<provider-message-1@example.com>"
    assert "<root@example.com>" in fake.sent[0]["references"]
    assert client.post(
        f"/api/v1/email/drafts/{draft_id}/send", headers=admin_session["headers"]
    ).status_code == 409


def test_reply_can_be_saved_to_gmail_drafts_idempotently(
    client: TestClient, admin_session: dict
) -> None:
    thread_id, _ = asyncio.run(insert_email_context(admin_session))
    fake = FakeGmail()
    app.dependency_overrides[get_gmail_service] = lambda: fake
    created = client.post(
        f"/api/v1/email/threads/{thread_id}/draft-reply",
        headers=admin_session["headers"],
        json={"text_body": "AI-assisted reply reviewed by a human"},
    )
    assert created.status_code == 201
    draft_id = created.json()["id"]

    saved = client.post(
        f"/api/v1/email/drafts/{draft_id}/save-to-gmail",
        headers=admin_session["headers"],
    )
    assert saved.status_code == 200
    assert saved.json()["status"] == DraftStatus.READY.value
    assert saved.json()["gmail_response_id"] == "gmail-draft-1"
    assert len(fake.drafts) == 1
    assert fake.drafts[0]["thread_id"] == "provider-thread-1"
    assert fake.drafts[0]["in_reply_to"] == "<provider-message-1@example.com>"
    assert "<root@example.com>" in fake.drafts[0]["references"]

    duplicate = client.post(
        f"/api/v1/email/drafts/{draft_id}/save-to-gmail",
        headers=admin_session["headers"],
    )
    assert duplicate.status_code == 200
    assert duplicate.json()["gmail_response_id"] == "gmail-draft-1"
    assert len(fake.drafts) == 1


def test_email_organization_isolation(client: TestClient, admin_session: dict) -> None:
    thread_id, _ = asyncio.run(insert_email_context(admin_session))
    other = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Other Organization",
            "full_name": "Other Admin",
            "email": "other-phase2@example.com",
            "password": "SecurePass123!",
        },
    ).json()
    headers = {"Authorization": f"Bearer {other['access_token']}"}
    assert client.get(f"/api/v1/email/threads/{thread_id}", headers=headers).status_code == 404
