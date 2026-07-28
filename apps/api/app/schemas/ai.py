import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.models.ai import ApprovalStatus, EmailCategory, GenerationStatus, ProcessingStatus, ReplyTone, Sentiment, Urgency

ShortAction = Annotated[str, Field(min_length=1, max_length=200)]


class EmailClassification(BaseModel):
    model_config = ConfigDict(extra="forbid")
    category: EmailCategory
    confidence: float = Field(ge=0, le=1)
    urgency: Urgency
    sentiment: Sentiment
    language: str = Field(min_length=2, max_length=50)
    requires_reply: bool
    requires_human_review: bool
    summary: str = Field(min_length=1, max_length=1000)
    requested_actions: list[ShortAction] = Field(default_factory=list, max_length=20)
    detected_customer_name: str | None = Field(default=None, max_length=320)
    detected_customer_email: EmailStr | None = None
    sales_probability: float = Field(ge=0, le=1)
    reasoning_summary: str = Field(min_length=1, max_length=500)

    @field_validator("requested_actions")
    @classmethod
    def distinct_actions(cls, value: list[str]) -> list[str]:
        return list(dict.fromkeys(item.strip() for item in value if item.strip()))


class ReplyContent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    subject: str = Field(min_length=1, max_length=998)
    text_body: str = Field(min_length=1, max_length=50_000)
    html_body: str = Field(min_length=1, max_length=100_000)


class AnalysisResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    email_message_id: uuid.UUID
    thread_id: uuid.UUID
    category: EmailCategory | None
    confidence: float | None
    urgency: Urgency | None
    sentiment: Sentiment | None
    language: str | None
    requires_reply: bool | None
    requires_human_review: bool | None
    summary: str | None
    requested_actions: list[str]
    detected_customer_name: str | None
    detected_customer_email: str | None
    detected_customer_id: uuid.UUID | None
    sales_probability: float | None
    reasoning_summary: str | None
    security_warning: str | None
    model_provider: str
    model_name: str
    prompt_version: str
    processing_status: ProcessingStatus
    error_message: str | None
    analyzed_at: datetime | None
    created_at: datetime


class AnalyzeRequest(BaseModel):
    force: bool = False


class GenerateReplyRequest(BaseModel):
    tone: ReplyTone = ReplyTone.PROFESSIONAL
    language: str | None = Field(default=None, min_length=2, max_length=50)
    additional_instructions: str | None = Field(default=None, max_length=2000)


class RegenerateReplyRequest(BaseModel):
    tone: ReplyTone | None = None
    language: str | None = Field(default=None, min_length=2, max_length=50)
    revision_instructions: str = Field(min_length=1, max_length=2000)


class AIReplyUpdate(BaseModel):
    recipient_emails: list[EmailStr] | None = Field(default=None, max_length=50)
    cc_emails: list[EmailStr] | None = Field(default=None, max_length=50)
    subject: str | None = Field(default=None, min_length=1, max_length=998)
    text_body: str | None = Field(default=None, min_length=1, max_length=50_000)
    html_body: str | None = Field(default=None, min_length=1, max_length=100_000)
    tone: ReplyTone | None = None
    language: str | None = Field(default=None, min_length=2, max_length=50)

    @model_validator(mode="after")
    def at_least_one_change(self) -> "AIReplyUpdate":
        if not self.model_fields_set:
            raise ValueError("At least one draft field is required")
        return self


class RejectReplyRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=500)


class AIReplyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    thread_id: uuid.UUID
    reply_to_message_id: uuid.UUID
    email_analysis_id: uuid.UUID
    recipient_emails: list[str]
    cc_emails: list[str]
    subject: str
    text_body: str
    html_body: str
    tone: ReplyTone
    language: str
    model_provider: str
    model_name: str
    prompt_version: str
    generation_status: GenerationStatus
    approval_status: ApprovalStatus
    generated_by_ai: bool
    reviewed_by_user_id: uuid.UUID | None
    approved_by_user_id: uuid.UUID | None
    approved_at: datetime | None
    rejection_reason: str | None
    gmail_response_id: str | None
    sent_at: datetime | None
    error_message: str | None
    created_at: datetime
    updated_at: datetime
