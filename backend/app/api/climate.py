from datetime import date
from typing import Optional
import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.schemas.climate import ClimateCurrentOut, ClimateDataOut, ClimateDataRangeOut, ClimateTrendOut, ClimateTrendPoint
from app.services.climate_service import ClimateService

router = APIRouter(prefix="/climate", tags=["Climate"])


@router.get("/data-range", response_model=ClimateDataRangeOut)
async def get_climate_data_range(db: AsyncSession = Depends(get_db)):
    """Real earliest/latest dates in climate_data -- the Digital Twin
    timeline uses this to bound its slider to actual available history
    instead of an arbitrary decorative range."""
    service = ClimateService(db)
    min_date, max_date = await service.get_data_range()
    total_days = (max_date - min_date).days + 1 if min_date and max_date else 0
    return ClimateDataRangeOut(min_date=min_date, max_date=max_date, total_days=total_days)


@router.get("/current", response_model=list[ClimateCurrentOut])
async def get_current_climate(db: AsyncSession = Depends(get_db)):
    service = ClimateService(db)
    rows = await service.get_current_conditions()
    return [
        ClimateCurrentOut(
            district_id=row.district_id,
            district_name=row.district.name if row.district else "",
            record_date=row.record_date,
            temperature_avg_c=row.temperature_avg_c,
            humidity_pct=row.humidity_pct,
            precipitation_mm=row.precipitation_mm,
            wind_speed_ms=row.wind_speed_ms,
            air_quality_index=row.air_quality_index,
        )
        for row in rows
    ]


@router.get("/as-of", response_model=list[ClimateCurrentOut])
async def get_climate_as_of(
    on_date: date = Query(..., description="Return each district's most recent reading on or before this date"),
    db: AsyncSession = Depends(get_db),
):
    """
    Real backing endpoint for the Digital Twin's historical timeline
    scrubber -- returns every district's actual climate_data reading
    closest to (on or before) the requested date, not a simulated or
    interpolated value. Districts with no data yet that far back are
    simply omitted from the response, so the globe/panels can show
    "no data for this date" honestly rather than a fabricated number.
    """
    service = ClimateService(db)
    rows = await service.get_conditions_as_of(on_date)
    return [
        ClimateCurrentOut(
            district_id=row.district_id,
            district_name=row.district.name if row.district else "",
            record_date=row.record_date,
            temperature_avg_c=row.temperature_avg_c,
            humidity_pct=row.humidity_pct,
            precipitation_mm=row.precipitation_mm,
            wind_speed_ms=row.wind_speed_ms,
            air_quality_index=row.air_quality_index,
        )
        for row in rows
    ]


@router.get("/history", response_model=list[ClimateDataOut])
async def get_climate_history(
    district_id: uuid.UUID,
    start_date: Optional[date] = Query(None),
    end_date: Optional[date] = Query(None),
    db: AsyncSession = Depends(get_db),
):
    service = ClimateService(db)
    rows = await service.get_district_history(district_id, start_date, end_date)
    return [ClimateDataOut.model_validate(r) for r in rows]


@router.get("/trends", response_model=ClimateTrendOut)
async def get_climate_trends(
    district_id: uuid.UUID,
    metric: str = Query("temperature_avg_c"),
    days: int = Query(30, ge=7, le=365),
    db: AsyncSession = Depends(get_db),
):
    service = ClimateService(db)
    trend = await service.compute_trend(district_id, metric, days)
    points = [
        ClimateTrendPoint(
            record_date=p.record_date,
            temperature_avg_c=p.temperature_avg_c,
            precipitation_mm=p.precipitation_mm,
            humidity_pct=p.humidity_pct,
        )
        for p in trend["points"]
    ]
    return ClimateTrendOut(
        district_id=district_id,
        metric=metric,
        points=points,
        trend_direction=trend["trend_direction"],
        change_pct=trend["change_pct"],
    )
