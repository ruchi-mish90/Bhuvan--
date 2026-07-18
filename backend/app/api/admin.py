import time
from datetime import date, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.config.settings import settings
from app.core.logging import app_logger
from app.core.security import require_admin_key
from app.models.climate import ClimateData
from app.models.district import District
from app.models.forecast import DisasterType
from app.repositories.district_repository import DistrictRepository
from app.services.climate_service import ClimateService
from app.services.disaster_service import DisasterService

router = APIRouter(prefix="/admin", tags=["Admin"], dependencies=[Depends(require_admin_key)])


@router.post("/ingest-climate")
async def trigger_climate_ingestion(
    days_back: int = Query(
        1,
        ge=1,
        le=730,
        description=(
            "How many days of REAL history to pull per district from NASA POWER "
            "(a genuine reanalysis archive going back to 1981, not synthetic data). "
            "Use a small number (1-7) for routine refresh, or a large one "
            "(365-730) for a one-time deep backfill that gives the ML risk "
            "models in app/ml/ meaningfully more real training data."
        ),
    ),
    db: AsyncSession = Depends(get_db),
):
    """
    Manually run NASA POWER + OpenAQ ingestion for every district, synchronously,
    without needing Celery/Redis running.

    For local dev / demo prep: run this once with days_back=365 (or 730) after
    setting up your .env to backfill real historical depth -- this directly
    improves the Simulation Lab's model training_samples and validation
    metrics, since both are trained on whatever's actually in climate_data.
    """
    district_repo = DistrictRepository(db)
    climate_service = ClimateService(db)
    districts = await district_repo.list(limit=1000)

    end = date.today()
    start = end - timedelta(days=days_back)

    total_days_written = 0
    errors = []
    for district in districts:
        try:
            total_days_written += await climate_service.ingest_district_from_nasa_power(district, start, end)
        except Exception as exc:  # noqa: BLE001
            app_logger.error(f"Manual ingestion failed for {district.code}: {exc}")
            errors.append({"district": district.code, "error": str(exc)})

    return {
        "districts_processed": len(districts),
        "days_written": total_days_written,
        "date_range": {"start": start.isoformat(), "end": end.isoformat()},
        "errors": errors,
        "note": (
            "AQI is only populated for the single most recent day per district "
            "per run (OpenAQ has no historical backfill on the free tier) -- "
            "the other fields (temperature, rainfall, wind, humidity) are real "
            "history for the full requested range."
        ),
    }


@router.post("/refresh-forecasts")
async def trigger_forecast_refresh(db: AsyncSession = Depends(get_db)):
    """
    Regenerates forecast_data for every district x disaster type using
    DisasterService (real ML model when there's enough pooled history,
    honestly-labeled heuristic fallback otherwise).

    This is the endpoint that actually makes Disaster Prediction /
    Dashboard risk numbers reflect the trained models rather than
    whatever was last seeded -- without a Celery worker running, nothing
    else calls this. Run it after a climate ingestion/backfill so the
    forecasts reflect the freshest data.
    """
    district_repo = DistrictRepository(db)
    disaster_service = DisasterService(db)
    districts = await district_repo.list(limit=1000)

    written = 0
    ml_used = 0
    fallback_used = 0
    errors = []
    for district in districts:
        for disaster_type in DisasterType:
            try:
                forecast = await disaster_service.generate_forecast_for_district(district.id, disaster_type)
                written += 1
                if forecast.model_version == "ml-gbr-v1":
                    ml_used += 1
                else:
                    fallback_used += 1
            except Exception as exc:  # noqa: BLE001
                app_logger.error(f"Forecast refresh failed for {district.code}/{disaster_type}: {exc}")
                errors.append({"district": district.code, "disaster_type": str(disaster_type), "error": str(exc)})

    return {
        "forecasts_written": written,
        "used_ml_model": ml_used,
        "used_heuristic_fallback": fallback_used,
        "errors": errors,
        "note": (
            "used_heuristic_fallback > 0 means those forecasts didn't have enough "
            "pooled historical data (30+ rows) to train a model -- run "
            "POST /admin/ingest-climate with a larger days_back first to fix that."
            if fallback_used > 0
            else "All forecasts used the real trained ML model."
        ),
    }


@router.get("/health-check")
async def system_health_check(db: AsyncSession = Depends(get_db)):
    """
    One-call readiness report for demo prep: are ingestion, AQI, and the ML
    models actually working right now, using real numbers pulled from the
    live database -- not a hardcoded 'all green' status. Run this before
    presenting to catch a silently-stale demo environment ahead of time
    instead of live on stage.
    """
    checks: dict = {}

    district_count = (await db.execute(select(func.count(District.id)))).scalar_one()
    checks["districts_seeded"] = {"ok": district_count > 0, "count": district_count}

    climate_row_count = (await db.execute(select(func.count(ClimateData.id)))).scalar_one()
    latest_record_date = (await db.execute(select(func.max(ClimateData.record_date)))).scalar_one()
    staleness_days = (date.today() - latest_record_date).days if latest_record_date else None
    checks["climate_data"] = {
        "ok": climate_row_count > 0 and staleness_days is not None and staleness_days <= 7,
        "total_rows": climate_row_count,
        "latest_record_date": latest_record_date.isoformat() if latest_record_date else None,
        "staleness_days": staleness_days,
        "detail": None if climate_row_count > 0 else "No climate data ingested yet -- run POST /admin/ingest-climate first.",
    }

    aqi_row_count = (
        await db.execute(select(func.count(ClimateData.id)).where(ClimateData.air_quality_index.isnot(None)))
    ).scalar_one()
    checks["aqi"] = {
        "ok": bool(settings.OPENAQ_API_KEY) and aqi_row_count > 0,
        "openaq_api_key_configured": bool(settings.OPENAQ_API_KEY),
        "rows_with_aqi": aqi_row_count,
        "detail": None if settings.OPENAQ_API_KEY else "OPENAQ_API_KEY not set -- AQI will show N/A everywhere.",
    }

    from app.models.forecast import ForecastData

    forecast_total = (await db.execute(select(func.count(ForecastData.id)))).scalar_one()
    ml_forecast_count = (
        await db.execute(select(func.count(ForecastData.id)).where(ForecastData.model_version == "ml-gbr-v1"))
    ).scalar_one()
    checks["disaster_forecasts"] = {
        "ok": forecast_total > 0 and ml_forecast_count > 0,
        "total_forecasts": forecast_total,
        "using_ml_model": ml_forecast_count,
        "using_heuristic_fallback_or_stale": forecast_total - ml_forecast_count,
        "detail": (
            "No forecasts generated yet -- run POST /admin/refresh-forecasts."
            if forecast_total == 0
            else (
                "Some/all forecasts are on the heuristic fallback or from an old seed -- "
                "run POST /admin/ingest-climate (large days_back) then POST /admin/refresh-forecasts."
                if ml_forecast_count < forecast_total
                else None
            )
        ),
    }

    from app.ml.risk_models import ARTIFACT_DIR

    model_files = list(ARTIFACT_DIR.glob("*.meta.json"))
    import json as _json

    model_reports = []
    for f in model_files:
        try:
            meta = _json.loads(f.read_text())
            age_hours = round((time.time() - meta["trained_at"]) / 3600, 1)
            model_reports.append({**meta, "age_hours": age_hours, "file": f.name})
        except Exception:  # noqa: BLE001
            continue
    checks["ml_models"] = {
        "ok": any(m.get("sufficient_data") for m in model_reports) if model_reports else False,
        "trained_models": model_reports,
        "detail": (
            "No models trained yet -- run a Simulation Lab scenario once to trigger training."
            if not model_reports
            else None
        ),
    }

    checks["redis_broadcast"] = {
        "ok": None,
        "detail": (
            "Not checked here (best-effort only) -- app works fully without Redis "
            "running; real-time push notifications are the only thing that degrades. "
            "See server logs for 'Skipping realtime broadcast' warnings to confirm."
        ),
    }

    overall_ok = all(c.get("ok") is not False for c in checks.values())
    return {"overall_ready": overall_ok, "checks": checks}
