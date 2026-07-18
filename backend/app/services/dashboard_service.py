from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import func, select

from app.models.district import District
from app.models.forecast import ForecastData
from app.repositories.alert_repository import AlertRepository
from app.repositories.forecast_repository import ForecastRepository


class DashboardService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.alert_repo = AlertRepository(session)
        self.forecast_repo = ForecastRepository(session)

    async def get_overview(self) -> dict:
        total_districts = (await self.session.execute(select(func.count(District.id)))).scalar_one()
        active_alerts = await self.alert_repo.get_active(limit=1000)
        top_risk = await self.forecast_repo.get_top_risk_districts(limit=5)

        return {
            "total_districts_monitored": total_districts or 0,
            "active_alerts_count": len(active_alerts),
            "top_risk_forecasts": top_risk,
        }

    async def get_metrics(self) -> dict:
        avg_risk = (
            await self.session.execute(select(func.avg(ForecastData.risk_score)))
        ).scalar_one_or_none() or 0.0
        active_alert_count = len(await self.alert_repo.get_active(limit=1000))

        return {
            "avg_national_risk_score": round(float(avg_risk), 2),
            "active_alert_count": active_alert_count,
        }

    async def get_alerts(self, limit: int = 20):
        return await self.alert_repo.get_active(limit)
