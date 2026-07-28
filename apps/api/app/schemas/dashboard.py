from pydantic import BaseModel

from app.schemas.auth import UserResponse


class DashboardSummary(BaseModel):
    total_customers: int
    active_customers: int
    total_products: int
    active_products: int
    current_user: UserResponse
    organization_name: str
