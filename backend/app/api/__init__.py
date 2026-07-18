from fastapi import APIRouter

from app.api import (
    admin,
    aqi,
    chat,
    climate,
    dashboard,
    disaster,
    district_health,
    districts,
    historical_trends,
    notifications,
    reports,
    satellite,
    simulation,
)

api_router = APIRouter()
api_router.include_router(dashboard.router)
api_router.include_router(climate.router)
api_router.include_router(disaster.router)
api_router.include_router(aqi.router)
api_router.include_router(satellite.router)
api_router.include_router(simulation.router)
api_router.include_router(chat.router)
api_router.include_router(reports.router)
api_router.include_router(notifications.router)
api_router.include_router(districts.router)
api_router.include_router(district_health.router)
api_router.include_router(historical_trends.router)
api_router.include_router(admin.router)
