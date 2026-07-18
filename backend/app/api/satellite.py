from typing import Optional
import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.schemas.satellite import SatelliteImageOut, SatelliteLayerOut
from app.services.satellite_service import SatelliteService

router = APIRouter(prefix="/satellite", tags=["Satellite"])


@router.get("/images", response_model=list[SatelliteImageOut])
async def get_satellite_images(
    district_id: Optional[uuid.UUID] = Query(None),
    layer_type: Optional[str] = Query(None),
    limit: int = Query(30, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
):
    service = SatelliteService(db)
    rows = await service.get_images(district_id, layer_type, limit)
    return [SatelliteImageOut.model_validate(r) for r in rows]


@router.get("/layers", response_model=list[SatelliteLayerOut])
async def get_satellite_layers(db: AsyncSession = Depends(get_db)):
    service = SatelliteService(db)
    return service.get_layers()


@router.get("/history", response_model=list[SatelliteImageOut])
async def get_satellite_history(
    district_id: uuid.UUID,
    days: int = Query(90, ge=1, le=365),
    db: AsyncSession = Depends(get_db),
):
    service = SatelliteService(db)
    rows = await service.get_history(district_id, days)
    return [SatelliteImageOut.model_validate(r) for r in rows]
