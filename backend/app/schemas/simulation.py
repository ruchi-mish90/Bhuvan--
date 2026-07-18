import uuid
from typing import Any, Dict, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.models.forecast import DisasterType
from app.models.simulation import SimulationStatus
from app.schemas.common import ORMModel


class SimulationRunRequest(BaseModel):
    district_id: uuid.UUID
    disaster_type: DisasterType
    parameters: Dict[str, Any] = {}


class SimulationOut(ORMModel):
    id: uuid.UUID
    district_id: uuid.UUID
    disaster_type: DisasterType
    status: SimulationStatus
    progress_pct: float
    result: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None


class QuickFloodRequest(BaseModel):
    """Manual-parameter Simulation Lab inputs. No district_id required --
    this mode works standalone, but accepts optional area/population so the
    UI can prefill defaults from a selected district and still let the user
    override them."""

    rainfall_mm: float = Field(ge=0, le=500)
    temperature_c: float = Field(ge=-10, le=55)
    river_level_m: float = Field(ge=0, le=15)
    population_density_per_km2: float = Field(ge=0, le=50000)
    humidity_pct: float = Field(ge=0, le=100)
    land_cover: str = Field(description="One of: urban, agricultural, forest, wetland, barren")
    area_km2: Optional[float] = Field(default=None, gt=0)


class QuickFloodResponse(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    water_depth_m: float
    flood_probability_pct: float
    affected_population: int
    economic_loss_usd: int
    infrastructure_risk: float
    method: str
    inputs: Dict[str, Any]
    breakdown: Dict[str, Any]
    assumptions: Dict[str, Any]
