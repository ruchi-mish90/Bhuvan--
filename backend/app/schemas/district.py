import uuid
from typing import Optional

from pydantic import BaseModel

from app.schemas.common import TimestampedORMModel


class DistrictBase(BaseModel):
    name: str
    state: str
    code: str
    latitude: float
    longitude: float
    population: Optional[int] = None
    area_sq_km: Optional[float] = None


class DistrictCreate(DistrictBase):
    geojson_url: Optional[str] = None


class DistrictOut(TimestampedORMModel, DistrictBase):
    id: uuid.UUID
    geojson_url: Optional[str] = None
