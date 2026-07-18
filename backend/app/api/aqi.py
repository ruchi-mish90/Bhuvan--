import uuid
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.schemas.aqi import AQIDistrictForecast, AQIOverviewOut
from app.services.aqi_service import AQIService

router = APIRouter(prefix="/aqi", tags=["Air Quality"])


def _to_district_forecast(r: dict) -> AQIDistrictForecast:
    return AQIDistrictForecast(
        district_id=r["district"].id,
        district_name=r["district"].name,
        state=r["district"].state,
        predicted_aqi=r["predicted_aqi"],
        aqi_category=r["aqi_category"],
        model_version=r["model_version"],
        confidence_pct=r["confidence_pct"],
        model_metadata=r["model_metadata"],
        dataset_info=r["dataset_info"],
        explanation=r.get("explanation"),
        impact=r.get("impact"),
        recommendations=r.get("recommendations", []),
    )


@router.get("", response_model=AQIOverviewOut)
async def get_aqi_overview(
    horizon_days: int = Query(3, ge=1, le=14),
    db: AsyncSession = Depends(get_db),
):
    service = AQIService(db)
    results = await service.list_forecasts(horizon_days)
    districts = [_to_district_forecast(r) for r in results]
    districts.sort(key=lambda d: d.predicted_aqi or 0, reverse=True)
    return AQIOverviewOut(generated_at=date.today(), horizon_days=horizon_days, districts=districts)


@router.get("/{district_id}", response_model=AQIDistrictForecast)
async def get_aqi_forecast(
    district_id: uuid.UUID,
    horizon_days: int = Query(3, ge=1, le=14),
    db: AsyncSession = Depends(get_db),
):
    service = AQIService(db)
    result = await service.get_forecast(district_id, horizon_days)
    if not result:
        raise HTTPException(status_code=404, detail="District not found")
    return _to_district_forecast(result)
