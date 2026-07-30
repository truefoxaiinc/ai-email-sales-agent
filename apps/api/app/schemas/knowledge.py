import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.knowledge import KnowledgeSourceStatus


class KnowledgeSourceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    source_type: str
    title: str
    description: str | None
    original_filename: str
    mime_type: str
    file_size: int
    file_hash: str
    status: KnowledgeSourceStatus
    version: int
    language: str | None
    product_id: uuid.UUID | None
    policy_category: str | None
    effective_from: date | None
    effective_until: date | None
    uploaded_by_user_id: uuid.UUID
    approved_by_user_id: uuid.UUID | None
    approved_at: datetime | None
    rejected_by_user_id: uuid.UUID | None
    rejected_at: datetime | None
    rejection_reason: str | None
    processing_started_at: datetime | None
    processing_completed_at: datetime | None
    ingestion_error: str | None
    supersedes_source_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime


class KnowledgeSourcePage(BaseModel):
    items: list[KnowledgeSourceResponse]
    total: int
    page: int
    page_size: int


class RejectKnowledgeSource(BaseModel):
    reason: str = Field(min_length=3, max_length=1000)


class KnowledgeSearchRequest(BaseModel):
    query: str = Field(min_length=2, max_length=1000)
    product_id: uuid.UUID | None = None
    policy_category: str | None = Field(default=None, max_length=100)
    source_type: str | None = Field(default=None, max_length=30)
    language: str | None = Field(default=None, max_length=20)
    include_history: bool = False
    top_k: int | None = Field(default=None, ge=1, le=50)


class KnowledgeSearchResult(BaseModel):
    chunk_id: uuid.UUID
    source_id: uuid.UUID
    source_title: str
    source_type: str
    source_version: int
    supporting_excerpt: str
    page_number: int | None
    section_name: str | None
    heading_path: list[str]
    source_row_number: int | None
    product_id: uuid.UUID | None
    policy_category: str | None
    effective_from: date | None
    effective_until: date | None
    vector_score: float
    lexical_score: float
    combined_score: float
    source_status: KnowledgeSourceStatus


class KnowledgeSearchResponse(BaseModel):
    query_id: uuid.UUID
    results: list[KnowledgeSearchResult]


class GroundedAnswerRequest(KnowledgeSearchRequest):
    pass


class KnowledgeCitation(BaseModel):
    source_id: uuid.UUID
    source_title: str
    source_version: int
    chunk_id: uuid.UUID
    page_number: int | None
    section_name: str | None
    source_row_number: int | None
    supporting_excerpt: str


class GroundedAnswerResponse(BaseModel):
    answer_id: uuid.UUID
    answer: str
    citations: list[KnowledgeCitation]
    grounded: bool
    confidence_label: str
    review_status: str
