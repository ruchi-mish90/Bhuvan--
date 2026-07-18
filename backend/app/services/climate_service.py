import uuid
from datetime import date, timedelta
from typing import Optional, Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import app_logger
from app.integrations.nasa.power_client import nasa_power_client
from app.integrations.openaq.client import openaq_client
from app.models.climate import ClimateData
from app.models.district import District
from app.repositories.climate_repository import ClimateRepository
from app.repositories.district_repository import DistrictRepository


class ClimateService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.climate_repo = ClimateRepository(session)
        self.district_repo = DistrictRepository(session)

    async def get_current_conditions(self) -> Sequence[ClimateData]:
        return await self.climate_repo.get_latest_all_districts()

    async def get_conditions_as_of(self, as_of: date) -> Sequence[ClimateData]:
        """Per-district readings as of a given date -- powers the Digital
        Twin's historical timeline scrubber with real backfilled data
        instead of a decorative slider."""
        return await self.climate_repo.get_as_of_all_districts(as_of)

    async def get_data_range(self) -> tuple:
        return await self.climate_repo.get_data_range()

    async def get_district_history(
        self, district_id: uuid.UUID, start: Optional[date], end: Optional[date]
    ) -> Sequence[ClimateData]:
        return await self.climate_repo.get_history(district_id, start, end)

    async def compute_trend(self, district_id: uuid.UUID, metric: str, days: int = 30) -> dict:
        history = await self.climate_repo.get_history(
            district_id, date.today() - timedelta(days=days), date.today()
        )
        values = [getattr(row, metric, None) for row in history]
        values = [v for v in values if v is not None]
        if len(values) < 2:
            return {"trend_direction": "stable", "change_pct": 0.0, "points": history}

        first, last = values[0], values[-1]
        change_pct = ((last - first) / first * 100) if first not in (0, None) else 0.0
        direction = "rising" if change_pct > 2 else "falling" if change_pct < -2 else "stable"
        return {"trend_direction": direction, "change_pct": round(change_pct, 2), "points": history}

    async def ingest_district_from_nasa_power(
        self, district: District, start: date, end: date
    ) -> int:
        """
        Pull NASA POWER daily data for a district's centroid and upsert
        into climate_data. Also attaches a current AQI reading (from OpenAQ,
        if configured) to the most recent day written. Returns number of
        days written. Used by the Celery scheduled ingestion task and can
        also be called directly for backfills.
        """
        raw = await nasa_power_client.fetch_daily_point(
            district.latitude, district.longitude, start, end
        )
        daily_records = nasa_power_client.transform_to_daily_records(raw)

        # AQI is a "current conditions" reading, not historical, so it only
        # gets attached to the latest day in this batch (OpenAQ doesn't
        # provide historical backfill in the free tier).
        latest_day_str = max(daily_records.keys()) if daily_records else None
        aqi_value = await openaq_client.fetch_aqi_for_point(district.latitude, district.longitude)

        written = 0
        for day_str, fields in daily_records.items():
            record_date = date(int(day_str[:4]), int(day_str[4:6]), int(day_str[6:8]))
            if day_str == latest_day_str and aqi_value is not None:
                fields = {**fields, "air_quality_index": aqi_value}

            existing = None
            history = await self.climate_repo.get_history(district.id, record_date, record_date)
            if history:
                existing = history[0]

            if existing:
                await self.climate_repo.update(existing, **fields)
            else:
                await self.climate_repo.create(
                    district_id=district.id,
                    record_date=record_date,
                    source="NASA_POWER",
                    **fields,
                )
            written += 1

        app_logger.info(f"Ingested {written} NASA POWER days for district {district.code}")
        return written
