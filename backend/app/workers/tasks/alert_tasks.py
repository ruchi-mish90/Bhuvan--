from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.core.logging import app_logger
from app.models.alert import Alert, AlertStatus
from app.models.forecast import ForecastData, RiskLevel
from app.repositories.alert_repository import AlertRepository
from app.services.notification_service import NotificationService
from app.models.notification import NotificationType
from app.workers.async_utils import run_async
from app.workers.celery_app import celery_app

ALERT_THRESHOLD = RiskLevel.HIGH  # generate an alert at HIGH or SEVERE


async def _generate_alerts_from_forecasts() -> int:
    async with AsyncSessionLocal() as session:
        alert_repo = AlertRepository(session)
        notification_service = NotificationService(session)

        result = await session.execute(
            select(ForecastData).where(
                ForecastData.risk_level.in_([RiskLevel.HIGH, RiskLevel.SEVERE])
            )
        )
        risky_forecasts = result.scalars().all()

        created = 0
        for forecast in risky_forecasts:
            # Avoid duplicate active alerts for the same district+disaster type
            existing = await session.execute(
                select(Alert).where(
                    Alert.district_id == forecast.district_id,
                    Alert.disaster_type == forecast.disaster_type,
                    Alert.status == AlertStatus.ACTIVE,
                )
            )
            if existing.scalar_one_or_none():
                continue

            alert = await alert_repo.create(
                district_id=forecast.district_id,
                disaster_type=forecast.disaster_type,
                severity=forecast.risk_level,
                title=f"{forecast.disaster_type.value.title()} risk elevated",
                message=(
                    f"Forecast risk score {forecast.risk_score} "
                    f"({forecast.risk_level.value}) for the next {forecast.horizon_days} days."
                ),
                status=AlertStatus.ACTIVE,
                source="forecast_engine",
                is_broadcast=True,
            )
            await notification_service.create_and_broadcast(
                title=alert.title,
                message=alert.message,
                type_=NotificationType.ALERT,
                related_entity_id=alert.id,
                related_entity_type="alert",
            )
            created += 1
        return created


@celery_app.task(name="app.workers.tasks.alert_tasks.generate_alerts_from_forecasts")
def generate_alerts_from_forecasts() -> int:
    app_logger.info("Scanning forecasts for new alerts")
    count = run_async(_generate_alerts_from_forecasts())
    app_logger.info(f"Alert generation complete: {count} new alerts")
    return count
