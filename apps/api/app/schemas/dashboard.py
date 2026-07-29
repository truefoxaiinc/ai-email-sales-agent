from pydantic import BaseModel

from app.schemas.auth import UserResponse


class DashboardSummary(BaseModel):
    total_customers: int
    active_customers: int
    total_products: int
    active_products: int
    current_user: UserResponse
    organization_name: str
    total_emails: int
    unread_threads: int
    total_quotes: int
    approved_quote_value: float
