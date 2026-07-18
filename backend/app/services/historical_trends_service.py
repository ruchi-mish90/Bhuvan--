"""
Historical Trends module (GIS + climate data engineering).

For every district, this derives ALL of the following purely from real
ingested `climate_data` rows -- nothing here is fabricated or interpolated
with invented values:

  - Rainfall / Temperature / AQI trend series: the district's own real daily
    readings, aggregated to a coarser bucket (weekly/monthly) only when the
    raw daily series would be too long to render as a useful chart. Gaps in
    the underlying data stay as gaps -- they are never filled in.
  - Flood / Heatwave / Drought "History": genuine multi-day episodes found
    by run-length-encoding consecutive days that cross the SAME documented
    IMD/CPCB-style thresholds already used for confidence estimation
    (app.ml.confidence.EXTREME_EVENT_RULES) -- one source of truth for
    "what counts as an extreme day" across the whole app, so this module's
    event history can never quietly drift from what DisasterService counts
    as `historical_events`.

If a district has no ingested climate_data rows at all, every section comes
back empty with `data_available: False` and an explicit note -- never a
plausible-looking placeholder history.
"""
from __future__ import annotations

import uuid
from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from app.ml.confidence import EXTREME_EVENT_RULES
from app.repositories.climate_repository import ClimateRepository
from app.repositories.district_repository import DistrictRepository

# A drought "event" needs SUSTAINED dryness, not one isolated dry day between
# two wetter ones -- meteorologically, a single dry day means nothing. Flood
# and heatwave episodes are meaningful even as a single qualifying day (a
# one-day heavy-rainfall or heatwave day is still a real, reportable event).
MIN_EPISODE_RUN_LENGTH = {"flood": 1, "heatwave": 1, "drought": 5}

DAILY_RESOLUTION_MAX_DAYS = 120   # show raw daily points up to ~4 months of span
WEEKLY_RESOLUTION_MAX_DAYS = 730  # weekly buckets up to ~2 years; monthly beyond that


def _pick_resolution(span_days: int) -> str:
    if span_days <= DAILY_RESOLUTION_MAX_DAYS:
        return "daily"
    if span_days <= WEEKLY_RESOLUTION_MAX_DAYS:
        return "weekly"
    return "monthly"


def _bucket_key_and_label(d: date, resolution: str) -> tuple:
    if resolution == "daily":
        return d.isoformat(), d
    if resolution == "weekly":
        monday = d - timedelta(days=d.weekday())
        return monday.isoformat(), monday
    month_start = date(d.year, d.month, 1)
    return month_start.isoformat(), month_start


def _aggregate_series(rows: Sequence[Any], field: str, resolution: str, how: str) -> List[Dict[str, Any]]:
    """`how` is 'sum' (rainfall -- a bucket's TOTAL precipitation is the
    meaningful number) or 'mean' (temperature/AQI -- daily-average metrics
    that don't sum meaningfully)."""
    buckets: Dict[str, list] = {}
    bucket_label: Dict[str, date] = {}
    for r in rows:
        value = getattr(r, field, None)
        if value is None:
            continue
        key, label = _bucket_key_and_label(r.record_date, resolution)
        buckets.setdefault(key, []).append(value)
        bucket_label[key] = label

    out = [
        {
            "date": bucket_label[key].isoformat(),
            "value": round(sum(values) if how == "sum" else sum(values) / len(values), 2),
            "sample_count": len(values),
        }
        for key, values in buckets.items()
    ]
    out.sort(key=lambda p: p["date"])
    return out


def _detect_episodes(rows: Sequence[Any], disaster_key: str) -> List[Dict[str, Any]]:
    """
    Run-length-encodes consecutive real days crossing the same documented
    threshold used elsewhere in this app for confidence estimation into
    distinct historical episodes -- e.g. 4 back-to-back heavy-rainfall days
    becomes ONE flood episode spanning those 4 days, not 4 separate rows.
    Every episode's dates and peak value are real readings; nothing is
    invented or smoothed over a data gap.
    """
    field_name, rule = EXTREME_EVENT_RULES.get(disaster_key, (None, None))
    if not field_name:
        return []

    ordered = sorted(rows, key=lambda r: r.record_date)
    qualifying = [
        (r.record_date, getattr(r, field_name))
        for r in ordered
        if getattr(r, field_name, None) is not None and rule(getattr(r, field_name))
    ]

    episodes: List[list] = []
    current: list = []
    prev_date: Optional[date] = None
    for d, value in qualifying:
        if prev_date is not None and (d - prev_date).days > 1:
            if current:
                episodes.append(current)
            current = []
        current.append((d, value))
        prev_date = d
    if current:
        episodes.append(current)

    min_run = MIN_EPISODE_RUN_LENGTH.get(disaster_key, 1)
    results = []
    for ep in episodes:
        if len(ep) < min_run:
            continue
        dates = [d for d, _ in ep]
        values = [v for _, v in ep]
        # Drought's qualifying condition is LOW rainfall, so its "peak"
        # severity is the driest (minimum) day in the episode; flood/
        # heatwave's peak severity is the maximum reading.
        peak = min(values) if disaster_key == "drought" else max(values)
        results.append({
            "start_date": dates[0].isoformat(),
            "end_date": dates[-1].isoformat(),
            "duration_days": (dates[-1] - dates[0]).days + 1,
            "peak_value": round(peak, 2),
            "metric": field_name,
        })
    results.sort(key=lambda e: e["start_date"], reverse=True)
    return results


class HistoricalTrendsService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.climate_repo = ClimateRepository(session)
        self.district_repo = DistrictRepository(session)

    async def get_trends(self, district_id: uuid.UUID) -> Optional[Dict[str, Any]]:
        district = await self.district_repo.get(district_id)
        if not district:
            return None

        rows = await self.climate_repo.get_full_history(district_id)
        if not rows:
            return {
                "district_id": district.id,
                "district_name": district.name,
                "state": district.state,
                "data_available": False,
                "record_count": 0,
                "date_range": None,
                "resolution": "none",
                "rainfall_trend": [],
                "temperature_trend": [],
                "aqi_trend": [],
                "flood_history": [],
                "heatwave_history": [],
                "drought_events": [],
                "note": "No climate data has been ingested yet for this district -- nothing to chart or aggregate.",
            }

        span_days = (rows[-1].record_date - rows[0].record_date).days + 1
        resolution = _pick_resolution(span_days)

        return {
            "district_id": district.id,
            "district_name": district.name,
            "state": district.state,
            "data_available": True,
            "record_count": len(rows),
            "date_range": {"start": rows[0].record_date.isoformat(), "end": rows[-1].record_date.isoformat()},
            "resolution": resolution,
            "rainfall_trend": _aggregate_series(rows, "precipitation_mm", resolution, "sum"),
            "temperature_trend": _aggregate_series(rows, "temperature_avg_c", resolution, "mean"),
            "aqi_trend": _aggregate_series(rows, "air_quality_index", resolution, "mean"),
            "flood_history": _detect_episodes(rows, "flood"),
            "heatwave_history": _detect_episodes(rows, "heatwave"),
            "drought_events": _detect_episodes(rows, "drought"),
            "note": (
                f"{len(rows)} real daily readings from {rows[0].record_date.isoformat()} to "
                f"{rows[-1].record_date.isoformat()}, aggregated to {resolution} buckets for charting. "
                "Flood/heatwave/drought history are real multi-day episodes detected from IMD/CPCB-style "
                "thresholds (see app.ml.confidence.EXTREME_EVENT_RULES) applied to this district's own "
                "readings -- not official disaster declarations."
            ),
        }
