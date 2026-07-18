from typing import Sequence

from sqlalchemy import select, desc

from app.models.forecast import ForecastData, DisasterType
from app.repositories.base import BaseRepository


class ForecastRepository(BaseRepository[ForecastData]):
    model = ForecastData

    async def get_latest_by_type(
        self, disaster_type: DisasterType, limit: int = 100
    ) -> Sequence[ForecastData]:
        result = await self.session.execute(
            select(ForecastData)
            .where(ForecastData.disaster_type == disaster_type)
            .order_by(desc(ForecastData.forecast_date), desc(ForecastData.risk_score))
            .limit(limit)
        )
        return result.scalars().all()

    async def get_top_risk_districts(self, limit: int = 10) -> Sequence[ForecastData]:
        result = await self.session.execute(
            select(ForecastData)
            .order_by(desc(ForecastData.forecast_date), desc(ForecastData.risk_score))
            .limit(limit)
        )
        return result.scalars().all()
