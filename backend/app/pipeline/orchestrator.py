"""
Pipeline orchestrator: Fetch -> Validate -> Clean -> Transform -> Aggregate
-> Store, matching the architecture in the project spec. This wraps the
lower-level ClimateService.ingest_district_from_nasa_power with the
explicit validation/cleaning/transformation stages for callers (e.g.
scripts/backfill_climate.py) that want the full pipeline rather than the
lightweight daily incremental path used by the scheduled Celery task.
"""
from datetime import date
from typing import Any, Dict, List

import pandas as pd
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import app_logger
from app.integrations.nasa.power_client import nasa_power_client
from app.integrations.openaq.client import openaq_client
from app.models.district import District
from app.pipeline.aggregation import aggregate_to_district_daily
from app.pipeline.cleaning import clean_daily_series
from app.pipeline.transformation import add_derived_features
from app.pipeline.validation import validate_record
from app.repositories.climate_repository import ClimateRepository

NUMERIC_FIELDS = [
    "temperature_avg_c",
    "temperature_min_c",
    "temperature_max_c",
    "humidity_pct",
    "precipitation_mm",
    "wind_speed_ms",
    "solar_radiation_kwh_m2",
]


async def run_climate_pipeline_for_district(
    session: AsyncSession, district: District, start: date, end: date
) -> int:
    app_logger.info(f"Pipeline: fetching NASA POWER data for {district.code}")
    raw = await nasa_power_client.fetch_daily_point(district.latitude, district.longitude, start, end)
    daily_records = nasa_power_client.transform_to_daily_records(raw)

    # AQI is a "current conditions" reading (OpenAQ's free tier has no
    # historical backfill), so -- same convention as
    # ClimateService.ingest_district_from_nasa_power -- it only ever gets
    # attached to the single most recent day in this batch, never
    # interpolated/cleaned alongside the NASA fields.
    latest_day_str = max(daily_records.keys()) if daily_records else None
    app_logger.info(f"[AQI] Pipeline: fetching current AQI for {district.code} ({district.latitude}, {district.longitude})")
    try:
        aqi_value = await openaq_client.fetch_aqi_for_point(district.latitude, district.longitude)
    except Exception as exc:  # noqa: BLE001
        # AQI is a nice-to-have current-conditions reading -- a failure here
        # (network blip, unexpected OpenAQ response shape, etc.) must never
        # abort ingestion of the real NASA POWER weather history below.
        app_logger.error(f"[AQI] Pipeline: unexpected error fetching AQI for {district.code}: {exc!r}; continuing without AQI.")
        aqi_value = None
    if aqi_value is None:
        app_logger.warning(f"[AQI] Pipeline: no AQI value available for {district.code}; air_quality_index will stay NULL for this run.")
    else:
        app_logger.info(f"[AQI] Pipeline: got AQI={aqi_value} for {district.code}, will attach to latest day {latest_day_str}")

    rows: List[Dict[str, Any]] = []
    for day_str, fields in daily_records.items():
        if not validate_record(fields):
            continue
        record_date = date(int(day_str[:4]), int(day_str[4:6]), int(day_str[6:8]))
        rows.append({"district_id": str(district.id), "record_date": record_date, **fields})

    if not rows:
        if aqi_value is not None:
            # NASA POWER has a several-day processing lag, so a range ending
            # "today" often returns zero weather rows even though OpenAQ AQI
            # (near-real-time) succeeded above. Persist it standalone rather
            # than discarding it.
            app_logger.info(
                f"[AQI] Pipeline: no NASA weather rows for {district.code} in {start}-{end} "
                f"(NASA POWER processing lag), but AQI={aqi_value} was fetched successfully -- "
                f"writing it standalone against {end}."
            )
            climate_repo = ClimateRepository(session)
            existing_rows = await climate_repo.get_history(district.id, end, end)
            aqi_fields = {"air_quality_index": aqi_value}
            if existing_rows:
                app_logger.info(
                    f"[DB] UPDATE climate_data id={existing_rows[0].id} district={district.code} "
                    f"date={end} fields=['air_quality_index'] (air_quality_index included: True)"
                )
                updated = await climate_repo.update(existing_rows[0], **aqi_fields)
                app_logger.info(f"[DB] Commit OK -- climate_data id={updated.id} air_quality_index={updated.air_quality_index}")
            else:
                app_logger.info(
                    f"[DB] INSERT climate_data district={district.code} date={end} "
                    f"fields=['air_quality_index'] (air_quality_index included: True)"
                )
                created = await climate_repo.create(
                    district_id=district.id,
                    record_date=end,
                    source="OPENAQ_ONLY",
                    **aqi_fields,
                )
                app_logger.info(f"[DB] Commit OK -- climate_data id={created.id} air_quality_index={created.air_quality_index}")
            return 1
        app_logger.warning(f"Pipeline: no valid records for {district.code} in range {start}-{end}")
        return 0

    df = pd.DataFrame(rows)
    df = clean_daily_series(df, NUMERIC_FIELDS)
    df = add_derived_features(df)
    df = aggregate_to_district_daily(df)

    # Attach AQI to the row for the latest day only, after cleaning/aggregation
    # so it's never touched by interpolation/outlier-clipping (those stages
    # are for real, densely-sampled NASA fields, not a single current-conditions
    # reading -- interpolating AQI would mean writing a fabricated value).
    if aqi_value is not None and latest_day_str is not None:
        latest_record_date = date(int(latest_day_str[:4]), int(latest_day_str[4:6]), int(latest_day_str[6:8]))
        match = df["record_date"] == latest_record_date
        if match.any():
            df.loc[match, "air_quality_index"] = aqi_value
            app_logger.info(f"[AQI] Pipeline: attached AQI={aqi_value} to {district.code} row for {latest_record_date}")
        else:
            app_logger.warning(
                f"[AQI] Pipeline: latest NASA day {latest_record_date} for {district.code} was dropped by "
                f"validation/cleaning, so AQI={aqi_value} has nowhere to attach and will be skipped this run."
            )

    write_fields = NUMERIC_FIELDS + ["air_quality_index"]
    climate_repo = ClimateRepository(session)
    written = 0
    for _, row in df.iterrows():
        fields = {k: row[k] for k in write_fields if k in row and pd.notna(row[k])}
        has_aqi = "air_quality_index" in fields
        existing_rows = await climate_repo.get_history(district.id, row["record_date"], row["record_date"])
        if existing_rows:
            app_logger.info(
                f"[DB] UPDATE climate_data id={existing_rows[0].id} district={district.code} "
                f"date={row['record_date']} fields={list(fields.keys())} (air_quality_index included: {has_aqi})"
            )
            updated = await climate_repo.update(existing_rows[0], **fields)
            app_logger.info(f"[DB] Commit OK -- climate_data id={updated.id} air_quality_index={updated.air_quality_index}")
        else:
            app_logger.info(
                f"[DB] INSERT climate_data district={district.code} date={row['record_date']} "
                f"fields={list(fields.keys())} (air_quality_index included: {has_aqi})"
            )
            created = await climate_repo.create(
                district_id=district.id,
                record_date=row["record_date"],
                source="NASA_POWER_PIPELINE",
                **fields,
            )
            app_logger.info(f"[DB] Commit OK -- climate_data id={created.id} air_quality_index={created.air_quality_index}")
        written += 1

    app_logger.info(f"Pipeline: wrote {written} cleaned records for {district.code}")
    return written
