import uuid
from datetime import date
from typing import Optional

from pydantic import BaseModel

from app.schemas.common import ORMModel


class SatelliteImageOut(ORMModel):
    id: uuid.UUID
    district_id: Optional[uuid.UUID] = None
    capture_date: date
    layer_type: str
    image_url: str
    thumbnail_url: Optional[str] = None
    bounding_box: Optional[str] = None
    resolution_m: Optional[float] = None
    provider: str
    cloud_cover_pct: Optional[float] = None


class SatelliteLayerOut(BaseModel):
    layer_id: str
    layer_name: str
    provider: str
    description: str
    tile_url_template: str
    default_opacity: float = 0.8
