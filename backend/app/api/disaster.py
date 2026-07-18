from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.models.forecast import DisasterType, RiskLevel
from app.schemas.disaster import DisasterDistrictRisk, DisasterOverviewOut
from app.services.disaster_service import DisasterService

router = APIRouter(prefix="/disaster", tags=["Disaster"])


def _risk_level_from_score(score: float) -> RiskLevel:
    if score >= 75:
        return RiskLevel.SEVERE
    if score >= 50:
        return RiskLevel.HIGH
    if score >= 25:
        return RiskLevel.MODERATE
    return RiskLevel.LOW


async def _build_overview(db: AsyncSession, disaster_type: DisasterType) -> DisasterOverviewOut:
    service = DisasterService(db)
    # Live ML inference for every district, scored against one pooled model
    # trained once per request (cached on disk up to MODEL_MAX_AGE_SECONDS) --
    # this is the real model-inference path, not a read of stale placeholder
    # rows, and every district gets its own confidence score + explanation.
    scores = await service.score_all_districts(disaster_type)
    all_districts = {d.id: d for d in await service.district_repo.list(limit=1000)}

    districts = []
    dataset_info = None
    for district_id, result in scores.items():
        district = all_districts.get(district_id)
        if district is None:
            continue
        dataset_info = dataset_info or result.get("dataset_info")
        score = result["score"]
        districts.append(
            DisasterDistrictRisk(
                district_id=district_id,
                district_name=district.name,
                state=district.state,
                risk_score=score,
                risk_level=_risk_level_from_score(score),
                probability_pct=min(99.0, score),
                confidence_pct=result["confidence_pct"],
                model_version=result["model_version"],
                model_metadata=result["model_metadata"],
                explanation=result.get("explanation"),
                impact=result.get("impact"),
                recommendations=result.get("recommendations", []),
            )
        )

    districts.sort(key=lambda d: d.risk_score, reverse=True)
    districts = districts[:50]
    national_score = round(sum(d.risk_score for d in districts) / len(districts), 2) if districts else 0.0
    high_risk_count = sum(1 for d in districts if d.risk_score >= 50)

    return DisasterOverviewOut(
        disaster_type=disaster_type,
        generated_at=date.today(),
        national_risk_score=national_score,
        high_risk_district_count=high_risk_count,
        dataset_info=dataset_info,
        districts=districts,
    )


@router.get("/flood", response_model=DisasterOverviewOut)
async def get_flood_risk(db: AsyncSession = Depends(get_db)):
    return await _build_overview(db, DisasterType.FLOOD)


@router.get("/cyclone", response_model=DisasterOverviewOut)
async def get_cyclone_risk(db: AsyncSession = Depends(get_db)):
    return await _build_overview(db, DisasterType.CYCLONE)


@router.get("/drought", response_model=DisasterOverviewOut)
async def get_drought_risk(db: AsyncSession = Depends(get_db)):
    return await _build_overview(db, DisasterType.DROUGHT)


@router.get("/heatwave", response_model=DisasterOverviewOut)
async def get_heatwave_risk(db: AsyncSession = Depends(get_db)):
    return await _build_overview(db, DisasterType.HEATWAVE)
