import json
import uuid
from typing import Any, Dict, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.forecast import DisasterType
from app.models.simulation import Simulation, SimulationStatus
from app.repositories.simulation_repository import SimulationRepository


class SimulationService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.simulation_repo = SimulationRepository(session)

    async def create_simulation(
        self,
        district_id: uuid.UUID,
        disaster_type: DisasterType,
        parameters: Dict[str, Any],
        user_id: Optional[uuid.UUID] = None,
    ) -> Simulation:
        simulation = await self.simulation_repo.create(
            district_id=district_id,
            disaster_type=disaster_type,
            parameters=json.dumps(parameters),
            status=SimulationStatus.QUEUED,
            user_id=user_id,
        )
        return simulation

    async def get_simulation(self, simulation_id: uuid.UUID) -> Optional[Simulation]:
        return await self.simulation_repo.get(simulation_id)
