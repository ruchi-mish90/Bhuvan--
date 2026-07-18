import uuid
from datetime import date, timedelta

from app.core.database import AsyncSessionLocal
from app.core.logging import app_logger
from app.repositories.climate_repository import ClimateRepository
from app.repositories.district_repository import DistrictRepository
from app.repositories.forecast_repository import ForecastRepository
from app.models.report import ReportStatus
from app.repositories.report_repository import ReportRepository
from app.services.report_service import ReportService
from app.workers.async_utils import run_async
from app.workers.celery_app import celery_app


async def _generate_report(report_id: str) -> None:
    async with AsyncSessionLocal() as session:
        report_repo = ReportRepository(session)
        report = await report_repo.get(uuid.UUID(report_id))
        if not report:
            app_logger.error(f"Report {report_id} not found, aborting generation")
            return

        report = await report_repo.update(report, status=ReportStatus.GENERATING)

        climate_repo = ClimateRepository(session)
        forecast_repo = ForecastRepository(session)
        district_repo = DistrictRepository(session)

        sections = {}
        if report.district_id:
            district = await district_repo.get(report.district_id)
            history = await climate_repo.get_history(
                report.district_id, date.today() - timedelta(days=30), date.today()
            )
            sections["District"] = f"{district.name}, {district.state}" if district else "Unknown"
            sections["Recent Climate Data (last 30 days)"] = [
                {
                    "date": str(r.record_date),
                    "temp_avg_c": r.temperature_avg_c,
                    "precip_mm": r.precipitation_mm,
                    "humidity_pct": r.humidity_pct,
                }
                for r in history
            ]
        else:
            top_risk = await forecast_repo.get_top_risk_districts(limit=20)
            sections["Top Risk Districts (all disaster types)"] = [
                {
                    "district_id": str(f.district_id),
                    "disaster_type": f.disaster_type.value,
                    "risk_score": f.risk_score,
                    "risk_level": f.risk_level.value,
                }
                for f in top_risk
            ]

        service = ReportService(session)
        await service.finalize_report(report, sections)


@celery_app.task(name="app.workers.tasks.report_tasks.generate_report_task")
def generate_report_task(report_id: str) -> None:
    app_logger.info(f"Generating report {report_id}")
    run_async(_generate_report(report_id))
    app_logger.info(f"Report {report_id} generation finished")
