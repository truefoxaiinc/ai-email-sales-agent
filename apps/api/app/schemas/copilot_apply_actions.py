import uuid
from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Any, Literal

from pydantic import Field, model_validator

from app.schemas.copilot_requirement_analysis import StrictModel


class CopilotApplyActionType(str, Enum):
    UPDATE_SALES_REQUIREMENT = "update_sales_requirement"
    APPLY_SELECTED_PRODUCT = "apply_selected_product"
    ADD_QUOTATION_LINE = "add_quotation_line"
    UPDATE_CUSTOMER_REQUIREMENT_METADATA = "update_customer_requirement_metadata"


class CopilotApplyRequest(StrictModel):
    confirmed: Literal[True]
    idempotency_key: str = Field(min_length=8, max_length=100)
    action_type: CopilotApplyActionType
    target_quote_id: uuid.UUID | None = None
    quantity: Decimal | None = Field(default=None, gt=0)
    unit: str | None = Field(default=None, min_length=1, max_length=50)

    @model_validator(mode="after")
    def action_payload_matches_type(self) -> "CopilotApplyRequest":
        if self.action_type == CopilotApplyActionType.ADD_QUOTATION_LINE:
            if self.target_quote_id is None or self.quantity is None:
                raise ValueError("Quotation line application requires target_quote_id and quantity")
        elif self.target_quote_id is not None:
            raise ValueError("target_quote_id is only valid for quotation line application")
        if self.action_type == CopilotApplyActionType.APPLY_SELECTED_PRODUCT and self.quantity is None:
            raise ValueError("Selected product application requires quantity")
        return self


class CopilotApplyResult(StrictModel):
    action_id: uuid.UUID
    recommendation_id: uuid.UUID
    action_type: CopilotApplyActionType
    status: str
    updated_entity_type: str
    updated_entity_id: uuid.UUID
    applied_fields: list[str]
    before_values: dict[str, Any]
    after_values: dict[str, Any]
    applied_at: datetime
    applied_by_user_id: uuid.UUID
    warnings: list[str]
