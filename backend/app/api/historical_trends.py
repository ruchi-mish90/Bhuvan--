import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.schemas.historical_trends import HistoricalTrendsOut
from app.services.historical_trends_service import HistoricalTrendsService

router = APIRouter(prefix="/historical-trends", tags=["Historical Trends"])


@router.get("/{district_id}", response_model=HistoricalTrendsOut)
async def get_historical_trends(district_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    """
    Rainfall/Temperature/AQI trend series plus Flood/Heatwave/Drought event
    history for one district -- all derived from this district's own real
    ingested climate_data rows (see HistoricalTrendsService). Returns
    data_available=False (not a 404 or a fabricated placeholder) when the
    district exists but has no climate data ingested yet.
    """
    service = HistoricalTrendsService(db)
    result = await service.get_trends(district_id)
    if result is None:
        raise HTTPException(status_code=404, detail="District not found")
    return HistoricalTrendsOut(**result)
