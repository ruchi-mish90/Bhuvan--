from datetime import date, timedelta

from app.core.database import AsyncSessionLocal
from app.core.logging import app_logger
from app.models.forecast import DisasterType
from app.repositories.district_repository import DistrictRepository
from app.services.climate_service import ClimateService
from app.services.disaster_service import DisasterService
from app.workers.async_utils import run_async
from app.workers.celery_app import celery_app


async def _ingest_all_districts_climate() -> int:
    async with AsyncSessionLocal() as session:
        district_repo = DistrictRepository(session)
        climate_service = ClimateService(session)
        districts = await district_repo.list(limit=1000)

        end = date.today()
        start = end - timedelta(days=1)  # daily incremental pull
        total = 0
        for district in districts:
            try:
                total += await climate_service.ingest_district_from_nasa_power(district, start, end)
            except Exception as exc:  # noqa: BLE001
                app_logger.error(f"Ingestion failed for {district.code}: {exc}")
        return total


@celery_app.task(name="app.workers.tasks.ingestion_tasks.ingest_all_districts_climate")
def ingest_all_districts_climate() -> int:
    app_logger.info("Starting scheduled NASA POWER ingestion for all districts")
    count = run_async(_ingest_all_districts_climate())
    app_logger.info(f"NASA POWER ingestion complete: {count} district-days written")
    return count


async def _refresh_all_forecasts() -> int:
    async with AsyncSessionLocal() as session:
        district_repo = DistrictRepository(session)
        disaster_service = DisasterService(session)
        districts = await district_repo.list(limit=1000)

        count = 0
        for district in districts:
            for disaster_type in DisasterType:
                await disaster_service.generate_forecast_for_district(district.id, disaster_type)
                count += 1
        return count


@celery_app.task(name="app.workers.tasks.ingestion_tasks.refresh_all_forecasts")
def refresh_all_forecasts() -> int:
    app_logger.info("Refreshing disaster forecasts for all districts")
    count = run_async(_refresh_all_forecasts())
    app_logger.info(f"Forecast refresh complete: {count} forecasts written")
    return count
