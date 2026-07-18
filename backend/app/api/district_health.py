import uuid
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.schemas.district_health import (
    DistrictHealthDetailOut,
    DistrictHealthListOut,
    DistrictHealthOut,
    DistrictHealthTrendPoint,
)
from app.services.district_health_service import DistrictHealthService

router = APIRouter(prefix="/district-health", tags=["District Health"])


def _to_out(row: dict) -> DistrictHealthOut:
    return DistrictHealthOut(
        district_id=row["district"].id,
        district_name=row["district"].name,
        state=row["district"].state,
        rank=row.get("rank", 0),
        health_score=row["health_score"],
        health_status=row["health_status"],
        temperature_score=row["temperature_score"],
        air_quality_score=row["air_quality_score"],
        resilience_score=row["resilience_score"],
        alert_score=row["alert_score"],
        dominant_risk_type=row["dominant_risk_type"],
        dominant_risk_score=row["dominant_risk_score"],
        active_alerts_count=row["active_alerts_count"],
        has_data=row["has_data"],
        risk_model_versions=row.get("risk_model_versions", {}),
    )


@router.get("", response_model=DistrictHealthListOut)
async def list_district_health(
    state: Optional[str] = Query(None, description="Filter to a single state"),
    db: AsyncSession = Depends(get_db),
) -> DistrictHealthListOut:
    service = DistrictHealthService(db)
    rows = await service.list_health(state)

    if not rows:
        return DistrictHealthListOut(
            generated_at=date.today(), national_avg_health_score=0.0, districts=[]
        )

    out = [_to_out(r) for r in rows]
    by_score = sorted(out, key=lambda r: r.health_score)
    avg = round(sum(r.health_score for r in out) / len(out), 1)

    return DistrictHealthListOut(
        generated_at=date.today(),
        national_avg_health_score=avg,
        healthiest_district=by_score[-1],
        most_critical_district=by_score[0],
        districts=by_score,
    )


@router.get("/{district_id}", response_model=DistrictHealthDetailOut)
async def get_district_health(
    district_id: uuid.UUID, db: AsyncSession = Depends(get_db)
) -> DistrictHealthDetailOut:
    service = DistrictHealthService(db)
    row = await service.get_health_detail(district_id)
    if not row:
        raise HTTPException(status_code=404, detail="District not found")

    base = _to_out(row)
    return DistrictHealthDetailOut(
        **base.model_dump(),
        trend=[
            DistrictHealthTrendPoint(date=p["date"], health_score=p["health_score"])
            for p in row["trend"]
        ],
    )
