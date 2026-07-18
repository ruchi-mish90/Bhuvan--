from typing import Sequence

from sqlalchemy import select, desc

from app.models.alert import Alert, AlertStatus
from app.repositories.base import BaseRepository


class AlertRepository(BaseRepository[Alert]):
    model = Alert

    async def get_active(self, limit: int = 50) -> Sequence[Alert]:
        result = await self.session.execute(
            select(Alert)
            .where(Alert.status == AlertStatus.ACTIVE)
            .order_by(desc(Alert.created_at))
            .limit(limit)
        )
        return result.scalars().all()
