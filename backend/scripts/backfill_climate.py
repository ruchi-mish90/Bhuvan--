"""
One-off historical backfill: runs the full ingestion pipeline
(fetch -> validate -> clean -> transform -> aggregate -> store) for every
district over an arbitrary date range. Useful for populating a fresh
Supabase database with, e.g., the last 2 years of climate history before
the daily incremental Celery task takes over.

Usage:
    python scripts/backfill_climate.py 2024-01-01 2024-12-31
"""
import asyncio
import sys
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.database import AsyncSessionLocal
from app.core.logging import app_logger
from app.pipeline.orchestrator import run_climate_pipeline_for_district
from app.repositories.district_repository import DistrictRepository


async def backfill(start: date, end: date) -> None:
    async with AsyncSessionLocal() as session:
        district_repo = DistrictRepository(session)
        districts = await district_repo.list(limit=1000)

        if not districts:
            app_logger.warning("No districts found. Run scripts/seed_districts.py first.")
            return

        for district in districts:
            try:
                await run_climate_pipeline_for_district(session, district, start, end)
            except Exception as exc:  # noqa: BLE001
                app_logger.error(f"Backfill failed for {district.code}: {exc}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python scripts/backfill_climate.py YYYY-MM-DD YYYY-MM-DD")
        sys.exit(1)

    start_date = datetime.strptime(sys.argv[1], "%Y-%m-%d").date()
    end_date = datetime.strptime(sys.argv[2], "%Y-%m-%d").date()
    asyncio.run(backfill(start_date, end_date))
