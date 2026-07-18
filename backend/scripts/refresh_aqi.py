"""
Refresh real, current AQI for every district from OpenAQ, independently of
the NASA POWER climate backfill.

AQI is a "right now" reading (OpenAQ's free tier doesn't provide historical
backfill), so there's no point re-running scripts/backfill_climate.py over a
multi-year date range just to update it -- that script only ever attaches
AQI to the single most recent day in whatever range you give it anyway.
This script instead attaches today's real AQI reading directly onto each
district's most recent climate_data row (or creates a bare row for today if
none exists yet).

Requires OPENAQ_API_KEY to be set in backend/.env
(free key: https://explorer.openaq.org/register)

Usage:
    cd backend
    python scripts/refresh_aqi.py
"""
import asyncio
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.config.settings import settings  # noqa: E402
from app.core.database import AsyncSessionLocal  # noqa: E402
from app.integrations.openaq.client import openaq_client  # noqa: E402
from app.ml.features import aqi_category  # noqa: E402
from app.repositories.climate_repository import ClimateRepository  # noqa: E402
from app.repositories.district_repository import DistrictRepository  # noqa: E402


async def main():
    if not settings.OPENAQ_API_KEY:
        print(
            "OPENAQ_API_KEY is not set in backend/.env -- nothing to do.\n"
            "Get a free key at https://explorer.openaq.org/register\n"
            "IMPORTANT: after editing .env, fully restart the backend process "
            "(Ctrl+C then re-run uvicorn) -- env vars are only read once, at "
            "process startup, so a running server won't pick up a key you "
            "just added."
        )
        return

    print(f"OPENAQ_API_KEY is set (starts with '{settings.OPENAQ_API_KEY[:4]}...'). Testing one request first...\n")

    async with AsyncSessionLocal() as _probe_session:
        _probe_district_repo = DistrictRepository(_probe_session)
        _probe_districts = await _probe_district_repo.list(limit=1)
        if _probe_districts:
            test_result = await openaq_client.fetch_aqi_for_point(
                _probe_districts[0].latitude, _probe_districts[0].longitude
            )
            if test_result is None:
                print(
                    "First test request returned no data. This can be a genuine "
                    "'no station nearby' for that one district, OR an invalid/expired "
                    "key, OR a network issue -- check the WARNING line just above "
                    "this (printed by the app logger) for the real HTTP status/body "
                    "OpenAQ returned. A 401/403 there means the key itself is rejected.\n"
                )
            else:
                print(f"Test request succeeded: {_probe_districts[0].name} -> AQI {test_result}. Key is working.\n")

    async with AsyncSessionLocal() as session:
        district_repo = DistrictRepository(session)
        climate_repo = ClimateRepository(session)
        districts = await district_repo.list(limit=1000)

        print(f"Refreshing real AQI for {len(districts)} districts from OpenAQ...\n")
        updated, no_station = 0, 0

        for district in districts:
            aqi_value = await openaq_client.fetch_aqi_for_point(district.latitude, district.longitude)

            if aqi_value is None:
                print(f"  {district.name:<25} no station within 25km / no recent PM2.5 data")
                no_station += 1
                continue

            latest = await climate_repo.get_latest_for_district(district.id)
            if latest is not None:
                await climate_repo.update(latest, air_quality_index=aqi_value)
                target_date = latest.record_date
            else:
                # No climate_data row at all yet for this district -- create
                # a bare one dated today so the AQI reading has somewhere to
                # live (temperature/rainfall fields stay null until you run
                # backfill_climate.py).
                await climate_repo.create(
                    district_id=district.id,
                    record_date=date.today(),
                    source="OPENAQ",
                    air_quality_index=aqi_value,
                )
                target_date = date.today()

            print(
                f"  {district.name:<25} AQI={aqi_value:>5.1f} "
                f"({aqi_category(aqi_value)}) -> {target_date}"
            )
            updated += 1

        print(f"\nDone. Updated: {updated}, no nearby station/data: {no_station}")


if __name__ == "__main__":
    asyncio.run(main())
