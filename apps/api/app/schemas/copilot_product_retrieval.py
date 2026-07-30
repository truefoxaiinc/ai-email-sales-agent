import uuid
from typing import Any

from pydantic import Field

from app.schemas.copilot_requirement_analysis import RequirementEvidence, StrictModel


class ProductRetrievalOptions(StrictModel):
    max_candidates: int = Field(default=10, ge=1, le=50)
    force_regenerate: bool = False
    idempotency_key: str | None = Field(default=None, min_length=8, max_length=100)


class ProductCandidate(StrictModel):
    product_id: uuid.UUID
    sku: str
    name: str
    manufacturer: str | None = None
    compatibility_summary: str
    matching_requirements: list[str]
    unmatched_requirements: list[str]
    missing_information: list[str]
    technical_warnings: list[str]
    confidence: str
    evidence: list[RequirementEvidence]
    score_components: dict[str, float]
    overall_score: float = Field(ge=0, le=100)
    human_confirmation_required: bool = True


class ProductRetrievalResult(StrictModel):
    candidates: list[ProductCandidate]
    blocked: bool
    blocking_reasons: list[str]
    source_requirement_run_id: uuid.UUID
    scoring_weights: dict[str, int]


class ProductRetrievalResponse(StrictModel):
    session_id: uuid.UUID
    run_id: uuid.UUID
    status: str
    result: ProductRetrievalResult
    recommendation_ids: list[uuid.UUID]


class ProductCandidateRunResponse(StrictModel):
    run_id: uuid.UUID
    session_id: uuid.UUID
    status: str
    result: ProductRetrievalResult
    created_at: Any
