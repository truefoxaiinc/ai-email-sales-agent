import uuid
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RequirementStatus(str, Enum):
    CONFIRMED = "confirmed"
    AMBIGUOUS = "ambiguous"
    CONFLICTING = "conflicting"
    MISSING = "missing"
    UNSUPPORTED = "unsupported"


class ConfidenceLabel(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    CONFLICTING_EVIDENCE = "conflicting_evidence"


class EvidenceSourceType(str, Enum):
    EMAIL_MESSAGE = "email_message"
    SALES_REQUIREMENT = "sales_requirement"
    EMAIL_ATTACHMENT = "email_attachment"
    APPROVED_KNOWLEDGE = "approved_knowledge"
    STRUCTURED_CUSTOMER = "structured_customer"
    STRUCTURED_PRODUCT = "structured_product"
    USER_INPUT = "user_input"


class RequirementEvidence(StrictModel):
    source_type: EvidenceSourceType
    source_resource_id: uuid.UUID
    source_title: str = Field(min_length=1, max_length=300)
    message_id: uuid.UUID | None = None
    knowledge_source_id: uuid.UUID | None = None
    chunk_id: uuid.UUID | None = None
    page_number: int | None = Field(default=None, ge=1)
    section: str | None = Field(default=None, max_length=300)
    supporting_excerpt: str = Field(min_length=1, max_length=500)
    supports_field: str = Field(min_length=1, max_length=100)
    organization_id: uuid.UUID


class AnalyzedRequirementField(StrictModel):
    field_name: str = Field(min_length=1, max_length=100)
    value: Any | None
    normalized_value: Any | None = None
    unit: str | None = Field(default=None, max_length=50)
    status: RequirementStatus
    confidence_label: ConfidenceLabel
    requires_human_confirmation: bool
    source_type: EvidenceSourceType | None = None
    source_resource_id: uuid.UUID | None = None
    evidence: list[RequirementEvidence] = Field(default_factory=list, max_length=10)
    warnings: list[str] = Field(default_factory=list, max_length=10)

    @model_validator(mode="after")
    def evidence_required_for_confirmed(self) -> "AnalyzedRequirementField":
        if self.status == RequirementStatus.CONFIRMED and not self.evidence:
            raise ValueError("Confirmed fields require evidence")
        if self.status in (RequirementStatus.MISSING, RequirementStatus.UNSUPPORTED) and self.value is not None:
            raise ValueError("Missing or unsupported fields cannot contain a value")
        return self


class RequirementConflict(StrictModel):
    field_name: str
    value_a: Any
    source_a: RequirementEvidence
    value_b: Any
    source_b: RequirementEvidence
    preferred_authoritative_source: str | None = None
    requires_human_resolution: bool = True
    explanation: str = Field(min_length=1, max_length=1000)


class MissingImportance(str, Enum):
    REQUIRED = "required"
    IMPORTANT = "important"
    OPTIONAL = "optional"


class MissingInformationItem(StrictModel):
    field_name: str = Field(min_length=1, max_length=100)
    importance: MissingImportance
    reason: str = Field(min_length=1, max_length=500)
    suggested_customer_question: str = Field(min_length=1, max_length=500)
    blocks_product_search: bool
    blocks_quotation: bool
    related_evidence: list[RequirementEvidence] = Field(default_factory=list, max_length=5)
    requires_human_review: bool = True


class RequirementAnalysis(StrictModel):
    summary: str = Field(min_length=1, max_length=2000)
    customer_objective: AnalyzedRequirementField
    requirements: list[AnalyzedRequirementField] = Field(max_length=100)
    missing_information: list[MissingInformationItem] = Field(default_factory=list, max_length=50)
    conflicts: list[RequirementConflict] = Field(default_factory=list, max_length=30)
    assumptions: list[str] = Field(default_factory=list, max_length=30)
    warnings: list[str] = Field(default_factory=list, max_length=30)
    ready_for_product_search: bool
    ready_for_quotation: bool


class CopilotAnalysisOptions(StrictModel):
    include_email_thread: bool = True
    include_sales_requirement: bool = True
    include_approved_knowledge: bool = False
    historical_context: bool = False
    force_regenerate: bool = False
    idempotency_key: str | None = Field(default=None, min_length=8, max_length=100)


class RequirementAnalysisResponse(StrictModel):
    session_id: uuid.UUID
    run_id: uuid.UUID
    status: str
    analysis: RequirementAnalysis
    recommendation_id: uuid.UUID | None
    warnings: list[str]


class MissingInformationResponse(StrictModel):
    session_id: uuid.UUID
    run_id: uuid.UUID
    status: str
    missing_information: list[MissingInformationItem]
    warnings: list[str]
