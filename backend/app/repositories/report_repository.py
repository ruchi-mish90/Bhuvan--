from typing import Sequence

from sqlalchemy import select, desc

from app.models.report import Report
from app.repositories.base import BaseRepository


class ReportRepository(BaseRepository[Report]):
    model = Report

    async def list_recent(self, limit: int = 50) -> Sequence[Report]:
        result = await self.session.execute(
            select(Report).order_by(desc(Report.created_at)).limit(limit)
        )
        return result.scalars().all()
