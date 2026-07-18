"""
Validation stage: checks raw ingested records for physically plausible
ranges before they proceed to cleaning/transformation. Invalid records are
dropped (and logged) rather than silently stored, since a bad NASA POWER
day (fill values, sensor gaps) could otherwise corrupt downstream risk
scoring.
"""
from typing import Any, Dict

from app.core.logging import app_logger

VALID_RANGES = {
    "temperature_avg_c": (-30, 60),
    "temperature_min_c": (-40, 55),
    "temperature_max_c": (-20, 60),
    "humidity_pct": (0, 100),
    "precipitation_mm": (0, 1000),
    "wind_speed_ms": (0, 120),
    "solar_radiation_kwh_m2": (0, 15),
    "air_quality_index": (0, 1000),
}


def validate_record(record: Dict[str, Any]) -> bool:
    for field, (low, high) in VALID_RANGES.items():
        value = record.get(field)
        if value is None:
            continue
        if not (low <= value <= high):
            app_logger.warning(f"Rejected record: {field}={value} out of range [{low}, {high}]")
            return False
    return True
