import uuid
from typing import List, Optional, Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.nasa.gibs_client import nasa_gibs_client
from app.models.satellite import SatelliteData
from app.repositories.satellite_repository import SatelliteRepository


class SatelliteService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.satellite_repo = SatelliteRepository(session)

    async def get_images(
        self, district_id: Optional[uuid.UUID], layer_type: Optional[str], limit: int = 30
    ) -> Sequence[SatelliteData]:
        return await self.satellite_repo.get_recent(district_id, layer_type, limit)

    async def get_history(self, district_id: uuid.UUID, days: int = 90) -> Sequence[SatelliteData]:
        return await self.satellite_repo.get_history(district_id, days)

    def get_layers(self) -> List[dict]:
        """Static-ish catalog of available GIBS map layers for the frontend layer switcher."""
        return nasa_gibs_client.list_layers()
