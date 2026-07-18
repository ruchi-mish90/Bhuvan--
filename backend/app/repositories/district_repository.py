from typing import Optional, Sequence

from sqlalchemy import select

from app.models.district import District
from app.repositories.base import BaseRepository


class DistrictRepository(BaseRepository[District]):
    model = District

    async def get_by_code(self, code: str) -> Optional[District]:
        result = await self.session.execute(select(District).where(District.code == code))
        return result.scalar_one_or_none()

    async def search(self, query: str, limit: int = 20) -> Sequence[District]:
        like = f"%{query}%"
        result = await self.session.execute(
            select(District)
            .where((District.name.ilike(like)) | (District.state.ilike(like)))
            .limit(limit)
        )
        return result.scalars().all()

    async def list_by_state(self, state: str) -> Sequence[District]:
        result = await self.session.execute(select(District).where(District.state == state))
        return result.scalars().all()
