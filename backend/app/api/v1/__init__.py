"""
Router principal API v1.
"""
from fastapi import APIRouter

from .health import router as health_router
from .agents import router as agents_router
from .orchestrator import router as orchestrator_router
from .products import router as products_router
from .orders import router as orders_router
from .customers import router as customers_router
from .analytics import router as analytics_router
from .campaigns import router as campaigns_router
from .webhooks import router as webhooks_router

api_router = APIRouter()

api_router.include_router(health_router, prefix="/health", tags=["health"])
api_router.include_router(agents_router, prefix="/agents", tags=["agents"])
api_router.include_router(orchestrator_router, prefix="/orchestrator", tags=["orchestrator"])
api_router.include_router(products_router, prefix="/products", tags=["products"])
api_router.include_router(orders_router, prefix="/orders", tags=["orders"])
api_router.include_router(customers_router, prefix="/customers", tags=["customers"])
api_router.include_router(analytics_router, prefix="/analytics", tags=["analytics"])
api_router.include_router(campaigns_router, prefix="/campaigns", tags=["campaigns"])
api_router.include_router(webhooks_router, prefix="/webhooks", tags=["webhooks"])
