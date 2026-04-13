from fastapi import APIRouter

from app.api.alerts import router as alerts_router
from app.api.auth import router as auth_router
from app.api.column_mappings import router as column_mappings_router
from app.api.data_sources import router as data_sources_router
from app.api.delivery import router as delivery_router
from app.api.health import router as health_router
from app.api.reports import router as reports_router
from app.api.schedules import router as schedules_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(auth_router)
api_router.include_router(data_sources_router)
api_router.include_router(column_mappings_router)
api_router.include_router(reports_router)
api_router.include_router(delivery_router)
api_router.include_router(schedules_router)
api_router.include_router(alerts_router)
