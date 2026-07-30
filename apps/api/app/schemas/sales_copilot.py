import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models.sales_copilot import CopilotRecommendationStatus, CopilotSessionStatus


class CopilotSessionCreate(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    objective: str | None = Field(default=None, max_length=4000)
    customer_id: uuid.UUID | None = None
    customer_contact_id: uuid.UUID | None = None
    email_thread_id: uuid.UUID | None = None
    sales_requirement_id: uuid.UUID | None = None
    quotation_id: uuid.UUID | None = None


class CopilotSessionUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    objective: str | None = Field(default=None, max_length=4000)
    status: Literal["active", "awaiting_review", "cancelled"] | None = None


class CopilotSessionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    organization_id: uuid.UUID
    created_by_user_id: uuid.UUID
    customer_id: uuid.UUID | None
    customer_contact_id: uuid.UUID | None
    email_thread_id: uuid.UUID | None
    sales_requirement_id: uuid.UUID | None
    quotation_id: uuid.UUID | None
    status: CopilotSessionStatus
    title: str
    objective: str | None
    model: str
    prompt_version: str
    context_snapshot_json: dict[str, Any]
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None
    archived_at: datetime | None


class CopilotRunRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    organization_id: uuid.UUID
    session_id: uuid.UUID
    run_type: str
    status: str
    structured_output_json: dict[str, Any]
    validation_result_json: dict[str, Any]
    evidence_json: list[Any]
    created_at: datetime
    completed_at: datetime | None


class CopilotRecommendationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    organization_id: uuid.UUID
    session_id: uuid.UUID
    run_id: uuid.UUID
    recommendation_type: str
    status: CopilotRecommendationStatus
    title: str
    summary: str
    rationale: str
    confidence_label: str
    assumptions_json: list[Any]
    warnings_json: list[Any]
    missing_information_json: list[Any]
    evidence_json: list[Any]
    reviewed_by_user_id: uuid.UUID | None
    reviewed_at: datetime | None
    rejection_reason: str | None
    created_at: datetime
    updated_at: datetime


class RecommendationReject(BaseModel):
    reason: str = Field(min_length=1, max_length=500)


class CopilotWorkspaceRead(BaseModel):
    session: CopilotSessionRead
    linked_resources: dict[str, dict[str, str] | None]
    runs: list[CopilotRunRead]
    recommendations: list[CopilotRecommendationRead]
    actions: list[dict[str, Any]]
    audit_timeline: list[dict[str, Any]]
