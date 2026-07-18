"""
Feature engineering for the climate risk models.

Deliberately simple, inspectable features rather than a black box: cyclical
day-of-year encoding (captures seasonality without a hard year boundary),
short-window rolling means (captures recent trend/persistence), a lag term,
and -- per disaster type -- a small set of *additional* same-day covariates
that are physically relevant to that hazard (e.g. humidity for drought,
solar radiation for heatwave). This keeps every model auditable: every input
can be printed and sanity-checked against the source climate_data rows, and
every model's `feature_importances_` can be mapped back to a human-readable
factor name for an honest "why" behind each score.

Data-honesty note: this app's `climate_data` table (sourced from NASA POWER)
has temperature, precipitation, humidity, wind speed, solar radiation and
AQI -- but it does NOT have barometric pressure, soil moisture, NDVI, land
cover class, or curated historical cyclone tracks. Rather than fabricate
those inputs, the models below use only what is genuinely ingested, plus one
purely geometric derived feature (coastal proximity, computed from each
district's real lat/long against the Indian coastline -- no external data
needed for that one). Anywhere the spec asks for a signal we don't have, the
model's `model_metadata.missing_signals` field says so explicitly instead of
silently pretending.
"""
from __future__ import annotations

import math
from typing import Sequence

import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# Disaster / metric wiring
# ---------------------------------------------------------------------------

# Primary metric each model is trained to project forward.
METRIC_BY_DISASTER = {
    "flood": "precipitation_mm",
    "cyclone": "wind_speed_ms",
    "drought": "precipitation_mm",
    "heatwave": "temperature_max_c",
    "aqi": "air_quality_index",
}

# Which direction of the metric means "worse" for this hazard. Flood and
# drought share the same underlying metric (precipitation_mm) but in
# OPPOSITE directions: a high rainfall percentile is bad for flood risk but
# good (low drought risk) for drought. Without this, both hazards would
# score identically off the same rainfall number -- which is exactly the
# "flood and drought both Severe for the same district on the same day" bug
# this mapping exists to prevent.
RISK_DIRECTION = {
    "flood": "high",
    "cyclone": "high",
    "drought": "low",
    "heatwave": "high",
    "aqi": "high",
}


def risk_score_from_percentile(disaster_key: str, percentile: float) -> float:
    """Converts a raw historical-percentile (0-100, 'how high is this value
    vs history') into a risk score in the correct direction for this hazard.
    For 'low' direction hazards (currently just drought), a LOW percentile
    (unusually little rainfall) is what's risky, so the score is inverted."""
    if RISK_DIRECTION.get(disaster_key) == "low":
        return round(100.0 - percentile, 1)
    return percentile

# Additional same-day covariates pulled in per disaster type, on top of the
# primary metric's own lag/rolling features -- these are the "Based on: ..."
# inputs from the product spec, limited to columns this app actually ingests.
EXTRA_COLUMNS_BY_DISASTER = {
    "flood": ["humidity_pct"],
    "cyclone": ["humidity_pct"],
    "drought": ["humidity_pct", "temperature_avg_c"],
    "heatwave": ["humidity_pct", "solar_radiation_kwh_m2", "wind_speed_ms"],
    "aqi": ["humidity_pct", "wind_speed_ms", "temperature_avg_c"],
}

# Signals the product spec calls for that this deployment does not currently
# ingest. Surfaced verbatim in API responses so confidence claims stay honest
# rather than implying a fuller feature set than what was actually used.
MISSING_SIGNALS_BY_DISASTER = {
    "flood": ["river_gauge_level", "elevation", "land_cover_class"],
    "cyclone": ["barometric_pressure", "historical_cyclone_tracks"],
    "drought": ["ndvi", "soil_moisture"],
    "heatwave": [],
    "aqi": [],
}

BASE_FEATURE_COLUMNS = ["sin_doy", "cos_doy", "roll_mean_7", "roll_mean_14", "lag_1"]

# Kept for backwards-compatible imports elsewhere in the codebase.
FEATURE_COLUMNS = BASE_FEATURE_COLUMNS


def feature_columns_for(disaster_key: str) -> list[str]:
    """The full ordered list of model input columns for one disaster/AQI key."""
    cols = list(BASE_FEATURE_COLUMNS)
    for extra in EXTRA_COLUMNS_BY_DISASTER.get(disaster_key, []):
        cols.append(f"{extra}_roll_mean_7")
    if disaster_key == "cyclone":
        cols.append("coastal_proximity_score")
    return cols


# ---------------------------------------------------------------------------
# Coastal proximity (real geometry, no external dataset required)
# ---------------------------------------------------------------------------

# Coarse reference points tracing India's mainland coastline (Gulf of Kutch
# down the west coast, around the southern tip, up the east coast to the
# Sundarbans). This is intentionally sparse -- it only needs to be dense
# enough that "nearest of these points" is a reasonable proxy for "distance
# to the coast", not a survey-grade coastline.
_INDIA_COASTLINE_REF_POINTS = [
    (23.7, 68.9), (22.5, 69.6), (21.6, 70.0), (20.9, 70.9), (20.3, 71.0),
    (19.1, 72.8), (18.5, 73.0), (17.7, 73.2), (15.5, 73.8), (14.8, 74.1),
    (12.9, 74.8), (11.9, 75.4), (10.5, 75.9), (9.0, 76.3), (8.1, 77.3),
    (8.3, 77.8), (9.3, 79.1), (10.8, 79.8), (12.0, 80.2), (13.7, 80.3),
    (16.0, 81.3), (17.7, 83.3), (19.3, 84.9), (20.3, 86.7), (21.6, 87.5),
    (22.0, 88.3), (21.9, 89.0),
]


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlambda / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def coastal_distance_km(latitude: float, longitude: float) -> float:
    """Straight-line distance (km) from a point to the nearest reference
    coastline vertex. A real, computed geometric feature -- not a stand-in
    for a satellite coastline layer, but not fabricated either."""
    return min(_haversine_km(latitude, longitude, lat, lon) for lat, lon in _INDIA_COASTLINE_REF_POINTS)


def coastal_proximity_score(latitude: float, longitude: float, cap_km: float = 400.0) -> float:
    """0-1 score, 1 = on the coast, 0 = >= cap_km inland. Monotonic decay so
    the model can learn 'closer to the coast -> higher cyclone exposure'
    without needing an unbounded raw-km feature."""
    dist = coastal_distance_km(latitude, longitude)
    return round(max(0.0, 1.0 - min(dist, cap_km) / cap_km), 4)


# ---------------------------------------------------------------------------
# AQI categorisation (CPCB National AQI breakpoints)
# ---------------------------------------------------------------------------

_AQI_BANDS = [
    (401, "Severe"),
    (301, "Very Poor"),
    (201, "Poor"),
    (101, "Moderate"),
    (51, "Satisfactory"),
    (0, "Good"),
]


def aqi_category(value: float) -> str:
    for threshold, label in _AQI_BANDS:
        if value >= threshold:
            return label
    return "Good"


# ---------------------------------------------------------------------------
# Frame building
# ---------------------------------------------------------------------------

def climate_rows_to_frame(rows: Sequence) -> pd.DataFrame:
    """Convert ORM ClimateData rows into a flat DataFrame for feature building."""
    records = [
        {
            "district_id": str(r.district_id),
            "record_date": r.record_date,
            "temperature_avg_c": r.temperature_avg_c,
            "temperature_max_c": r.temperature_max_c,
            "precipitation_mm": r.precipitation_mm,
            "humidity_pct": r.humidity_pct,
            "wind_speed_ms": r.wind_speed_ms,
            "solar_radiation_kwh_m2": r.solar_radiation_kwh_m2,
            "air_quality_index": r.air_quality_index,
            "source": getattr(r, "source", None),
        }
        for r in rows
    ]
    df = pd.DataFrame.from_records(records)
    if df.empty:
        return df
    df["record_date"] = pd.to_datetime(df["record_date"])
    df = df.sort_values(["district_id", "record_date"]).reset_index(drop=True)
    return df


def add_time_features(
    df: pd.DataFrame,
    metric: str,
    extra_columns: Sequence[str] = (),
    coastal_scores: "dict[str, float] | None" = None,
) -> pd.DataFrame:
    """Add cyclical date encoding + rolling/lag features for the primary
    metric, plus a 7-day rolling mean for each extra covariate, per district."""
    if df.empty:
        return df
    df = df.copy()
    doy = df["record_date"].dt.dayofyear
    df["sin_doy"] = np.sin(2 * math.pi * doy / 365.25)
    df["cos_doy"] = np.cos(2 * math.pi * doy / 365.25)

    grouped = df.groupby("district_id")[metric]
    df["roll_mean_7"] = grouped.transform(lambda s: s.rolling(7, min_periods=1).mean())
    df["roll_mean_14"] = grouped.transform(lambda s: s.rolling(14, min_periods=1).mean())
    df["lag_1"] = grouped.transform(lambda s: s.shift(1))

    for col in extra_columns:
        if col in df.columns:
            df[f"{col}_roll_mean_7"] = df.groupby("district_id")[col].transform(
                lambda s: s.rolling(7, min_periods=1).mean()
            )
        else:
            df[f"{col}_roll_mean_7"] = np.nan

    if coastal_scores is not None:
        df["coastal_proximity_score"] = df["district_id"].map(coastal_scores).fillna(0.0)

    return df


def feature_columns_for_metric(
    metric: str, extra_columns: Sequence[str], with_coastal: bool
) -> list[str]:
    cols = list(BASE_FEATURE_COLUMNS)
    cols += [f"{c}_roll_mean_7" for c in extra_columns]
    if with_coastal:
        cols.append("coastal_proximity_score")
    return cols


def build_training_frame(
    df: pd.DataFrame,
    metric: str,
    horizon_days: int,
    extra_columns: Sequence[str] = (),
    coastal_scores: "dict[str, float] | None" = None,
) -> pd.DataFrame:
    """
    Build a supervised-learning frame: features from day T, target = metric
    value at day T + horizon_days, for the same district. Rows without a
    valid target (end of each district's series) or valid features (the
    first row of each district's series, before lag_1 exists) are dropped.
    """
    df = add_time_features(df, metric, extra_columns, coastal_scores)
    if df.empty:
        return df
    df["target"] = df.groupby("district_id")[metric].shift(-horizon_days)
    feature_cols = feature_columns_for_metric(metric, extra_columns, coastal_scores is not None)
    feature_and_target_cols = feature_cols + ["target", metric]
    return df.dropna(subset=feature_and_target_cols).reset_index(drop=True)


def latest_feature_row(
    df: pd.DataFrame,
    district_id: str,
    metric: str,
    extra_columns: Sequence[str] = (),
    coastal_scores: "dict[str, float] | None" = None,
) -> pd.DataFrame | None:
    """Build the single most-recent feature row for one district (for live prediction)."""
    district_df = add_time_features(df[df["district_id"] == district_id], metric, extra_columns, coastal_scores)
    if district_df.empty:
        return None
    feature_cols = feature_columns_for_metric(metric, extra_columns, coastal_scores is not None)
    required = [c for c in feature_cols if c != "coastal_proximity_score"]
    last = district_df.dropna(subset=required).tail(1)
    return last if not last.empty else None


def historical_percentile(df: pd.DataFrame, metric: str, value: float) -> float:
    """
    Where does `value` fall in the all-time distribution of this metric
    (pooled across districts)? Returns 0-100. This is what turns a raw
    projected rainfall/wind/temperature number into a comparable risk score,
    and is the same idea as a climatological percentile used in real weather
    services, just computed directly from this app's own ingested history
    rather than a 30-year official normal (there usually isn't 30 years of
    data available in a fresh deployment).
    """
    values = df[metric].dropna().to_numpy()
    if len(values) == 0:
        return 50.0
    pct = float((values < value).mean() * 100)
    return round(pct, 1)
