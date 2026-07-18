import uuid
from datetime import date
from typing import List, Optional

from pydantic import BaseModel

from app.schemas.common import ORMModel


class ClimateDataOut(ORMModel):
    id: uuid.UUID
    district_id: uuid.UUID
    record_date: date
    temperature_avg_c: Optional[float] = None
    temperature_min_c: Optional[float] = None
    temperature_max_c: Optional[float] = None
    humidity_pct: Optional[float] = None
    precipitation_mm: Optional[float] = None
    wind_speed_ms: Optional[float] = None
    solar_radiation_kwh_m2: Optional[float] = None
    air_quality_index: Optional[float] = None
    source: str


class ClimateCurrentOut(BaseModel):
    """Shape consumed by Dashboard / Climate Monitor 'current conditions' widgets."""
    district_id: uuid.UUID
    district_name: str
    record_date: date
    temperature_avg_c: Optional[float] = None
    humidity_pct: Optional[float] = None
    precipitation_mm: Optional[float] = None
    wind_speed_ms: Optional[float] = None
    air_quality_index: Optional[float] = None


class ClimateDataRangeOut(BaseModel):
    """The real earliest/latest dates actually present in climate_data --
    used to bound the Digital Twin's historical timeline scrubber to real
    data instead of an arbitrary decorative range."""
    min_date: Optional[date] = None
    max_date: Optional[date] = None
    total_days: int = 0


class ClimateTrendPoint(BaseModel):
    record_date: date
    temperature_avg_c: Optional[float] = None
    precipitation_mm: Optional[float] = None
    humidity_pct: Optional[float] = None


class ClimateTrendOut(BaseModel):
    district_id: uuid.UUID
    metric: str
    points: List[ClimateTrendPoint]
    trend_direction: str  # "rising" | "falling" | "stable"
    change_pct: float
