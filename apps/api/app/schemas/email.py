import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator

from app.models.email import DraftStatus, EmailAccountStatus, MessageDirection
from app.models.ai import EmailCategory, ProcessingStatus, Sentiment, Urgency


class GmailConnectResponse(BaseModel):
    authorization_url: str


class GmailStatusResponse(BaseModel):
    connected: bool
    email_address: str | None = None
    status: EmailAccountStatus | None = None
    last_synced_at: datetime | None = None
    scopes: list[str] = []


class AttachmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    filename: str
    mime_type: str
    size_bytes: int


class MessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    thread_id: uuid.UUID
    sender_name: str | None
    sender_email: str | None
    recipient_emails: list[str]
    cc_emails: list[str]
    subject: str
    text_body: str | None
    html_body: str | None
    received_at: datetime | None
    sent_at: datetime | None
    direction: MessageDirection
    unread: bool
    has_attachments: bool
    attachments: list[AttachmentResponse] = []


class ThreadListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    subject: str
    participant_emails: list[str]
    last_message_at: datetime
    snippet: str
    unread: bool
    has_attachments: bool = False
    analysis: "ThreadAnalysisSummary | None" = None


class ThreadAnalysisSummary(BaseModel):
    category: EmailCategory | None
    confidence: float | None
    urgency: Urgency | None
    sentiment: Sentiment | None
    requires_reply: bool | None
    requires_human_review: bool | None
    sales_probability: float | None
    processing_status: ProcessingStatus
    security_warning: str | None


class ThreadDetail(ThreadListItem):
    messages: list[MessageResponse]


class DraftCreate(BaseModel):
    recipient_emails: list[EmailStr] | None = None
    cc_emails: list[EmailStr] = []
    subject: str | None = None
    text_body: str | None = None
    html_body: str | None = None

    @model_validator(mode="after")
    def body_required(self) -> "DraftCreate":
        if not (self.text_body and self.text_body.strip()) and not (
            self.html_body and self.html_body.strip()
        ):
            raise ValueError("A reply body is required")
        return self


class DraftResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    thread_id: uuid.UUID
    recipient_emails: list[str]
    cc_emails: list[str]
    subject: str
    text_body: str | None
    html_body: str | None
    status: DraftStatus
    gmail_response_id: str | None
    sent_at: datetime | None
    created_at: datetime


class SyncStats(BaseModel):
    fetched: int
    created: int
    updated: int
    skipped: int
    failed: int
