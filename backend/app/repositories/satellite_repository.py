import uuid
from datetime import date, timedelta
from typing import Optional, Sequence

from sqlalchemy import select, desc

from app.models.satellite import SatelliteData
from app.repositories.base import BaseRepository


class SatelliteRepository(BaseRepository[SatelliteData]):
    model = SatelliteData

    async def get_recent(
        self, district_id: Optional[uuid.UUID] = None, layer_type: Optional[str] = None, limit: int = 30
    ) -> Sequence[SatelliteData]:
        stmt = select(SatelliteData).order_by(desc(SatelliteData.capture_date)).limit(limit)
        if district_id:
            stmt = stmt.where(SatelliteData.district_id == district_id)
        if layer_type:
            stmt = stmt.where(SatelliteData.layer_type == layer_type)
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def get_history(
        self, district_id: uuid.UUID, days: int = 90
    ) -> Sequence[SatelliteData]:
        since = date.today() - timedelta(days=days)
        result = await self.session.execute(
            select(SatelliteData)
            .where(SatelliteData.district_id == district_id, SatelliteData.capture_date >= since)
            .order_by(SatelliteData.capture_date)
        )
        return result.scalars().all()
