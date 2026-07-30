from fastapi import APIRouter

from app.api.v1.auth import router as auth_router
from app.api.v1.ai_email import router as ai_email_router
from app.api.v1.customers import router as customers_router
from app.api.v1.dashboard import router as dashboard_router
from app.api.v1.email import router as email_router
from app.api.v1.gmail import router as gmail_router
from app.api.v1.organization import router as organization_router
from app.api.v1.products import router as products_router
from app.api.v1.sales_requirements import router as sales_requirements_router
from app.api.v1.quotes import router as quotes_router
from app.api.v1.system import router as system_router
from app.api.v1.knowledge import router as knowledge_router
from app.api.v1.sales_copilot import router as sales_copilot_router

api_router = APIRouter()
api_router.include_router(auth_router)
api_router.include_router(customers_router)
api_router.include_router(products_router)
api_router.include_router(dashboard_router)
api_router.include_router(gmail_router)
api_router.include_router(email_router)
api_router.include_router(ai_email_router)
api_router.include_router(sales_requirements_router)
api_router.include_router(quotes_router)
api_router.include_router(organization_router)
api_router.include_router(system_router)
api_router.include_router(knowledge_router)
api_router.include_router(sales_copilot_router)
