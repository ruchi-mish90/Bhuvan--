from app.models.simulation import Simulation
from app.repositories.base import BaseRepository


class SimulationRepository(BaseRepository[Simulation]):
    model = Simulation
