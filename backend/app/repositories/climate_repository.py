import uuid
from datetime import date, timedelta
from typing import Optional, Sequence

from sqlalchemy import select, desc, func
from sqlalchemy.orm import selectinload

from app.models.climate import ClimateData
from app.repositories.base import BaseRepository


class ClimateRepository(BaseRepository[ClimateData]):
    model = ClimateData

    async def get_latest_for_district(self, district_id: uuid.UUID) -> Optional[ClimateData]:
        result = await self.session.execute(
            select(ClimateData)
            .where(ClimateData.district_id == district_id)
            .order_by(desc(ClimateData.record_date))
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def get_latest_all_districts(self) -> Sequence[ClimateData]:
        """Latest climate row per district using a lateral-style subquery pattern."""
        subq = (
            select(
                ClimateData.district_id,
                ClimateData.record_date,
            )
            .distinct(ClimateData.district_id)
            .order_by(ClimateData.district_id, desc(ClimateData.record_date))
        ).subquery()

        result = await self.session.execute(
            select(ClimateData)
            .join(
                subq,
                (ClimateData.district_id == subq.c.district_id)
                & (ClimateData.record_date == subq.c.record_date),
            )
            .options(selectinload(ClimateData.district))
        )
        return result.scalars().all()

    async def get_as_of_all_districts(self, as_of: date) -> Sequence[ClimateData]:
        """
        Per-district reading closest to (on or before) `as_of` -- the real
        query behind the Digital Twin's historical timeline scrubber. Same
        lateral-latest pattern as get_latest_all_districts, just bounded by
        an upper date instead of always taking the true latest row.
        """
        subq = (
            select(
                ClimateData.district_id,
                ClimateData.record_date,
            )
            .where(ClimateData.record_date <= as_of)
            .distinct(ClimateData.district_id)
            .order_by(ClimateData.district_id, desc(ClimateData.record_date))
        ).subquery()

        result = await self.session.execute(
            select(ClimateData)
            .join(
                subq,
                (ClimateData.district_id == subq.c.district_id)
                & (ClimateData.record_date == subq.c.record_date),
            )
            .options(selectinload(ClimateData.district))
        )
        return result.scalars().all()

    async def get_data_range(self) -> tuple[Optional[date], Optional[date]]:
        """The real earliest/latest record_date across all of climate_data --
        used to bound the Digital Twin timeline to actual available data."""
        result = await self.session.execute(
            select(func.min(ClimateData.record_date), func.max(ClimateData.record_date))
        )
        return result.one()

    async def get_full_history(self, district_id: uuid.UUID) -> Sequence[ClimateData]:
        """
        Every ingested climate row for one district, oldest first -- the
        real basis for the Historical Trends module's charts and event
        detection. Deliberately no date-window default like get_history's
        30-day one: a trend/history feature needs everything that's
        actually been ingested, not a recent slice.
        """
        result = await self.session.execute(
            select(ClimateData)
            .where(ClimateData.district_id == district_id)
            .order_by(ClimateData.record_date)
        )
        return result.scalars().all()

    async def get_history(
        self,
        district_id: uuid.UUID,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
    ) -> Sequence[ClimateData]:
        end_date = end_date or date.today()
        start_date = start_date or (end_date - timedelta(days=30))
        result = await self.session.execute(
            select(ClimateData)
            .where(
                ClimateData.district_id == district_id,
                ClimateData.record_date >= start_date,
                ClimateData.record_date <= end_date,
            )
            .order_by(ClimateData.record_date)
        )
        return result.scalars().all()

    async def get_all_history(
        self,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
    ) -> Sequence[ClimateData]:
        """
        All climate rows across every district in the given window, ordered
        for time-series feature building. Used to train the pooled
        cross-district ML risk models (app/ml/risk_models.py) — pooling
        across districts gives the model far more training rows than any
        single district accumulates on its own.
        """
        end_date = end_date or date.today()
        start_date = start_date or (end_date - timedelta(days=730))
        result = await self.session.execute(
            select(ClimateData)
            .where(
                ClimateData.record_date >= start_date,
                ClimateData.record_date <= end_date,
            )
            .order_by(ClimateData.district_id, ClimateData.record_date)
        )
        return result.scalars().all()
