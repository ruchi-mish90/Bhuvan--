"""
Deterministic, multi-factor confidence estimation for every prediction this
app makes (disaster risk scores, AQI forecasts). Never an arbitrary number --
combines four independently-computed, explainable factors:

  1. Historical data coverage -- how much pooled training history the
     underlying model was actually fit on, in BOTH real calendar span
     (`training_years`) and row count (`n_samples`), since a model trained
     on 3 years of one weekly reading is in a different position than one
     trained on 3 years of dense daily pooled readings.
  2. Missing values -- how complete THIS specific district's own recent
     readings are for the field(s) this prediction actually uses. Computed
     per-request from the real rows just fetched for this district, not
     from the pooled training set (a district with gappy recent data should
     get a visibly lower confidence than one with a clean feed, even if
     both share the same underlying trained model).
  3. Model stability -- the trained model's own held-out R^2 (how well it
     explains variance it did NOT see during training). This is the
     honest generalization signal; a model can fit its training data
     perfectly and still be unstable out-of-sample.
  4. Data quality -- the trained model's held-out MAE, normalized against a
     documented typical scale for that metric. Large absolute errors
     relative to the metric's natural day-to-day range point to noisier or
     lower-quality underlying data, distinct from a pure stability problem.

Each factor is reduced to a 0-1 score; the final percentage is a FIXED,
documented weighted sum (see CONFIDENCE_WEIGHTS) -- the same formula runs
every time, for every district, for every disaster type. Nothing here is
randomly generated, hand-tuned per request, or backfilled with a guess.

Matches (and extends) this example shape:
    {
      "risk": 82,
      "confidence": 91,
      "confidence_level": "High",
      "training_years": 12,
      "historical_events": 164
    }
"""
from __future__ import annotations

from typing import Any, Dict, Optional, Sequence

from app.ml.explain import confidence_level_label

# Typical measurement scale per metric, used ONLY to normalize the trained
# model's held-out MAE into a 0-1 "data quality" score -- an 8mm average
# error on a metric that typically swings ~50mm/day is a very different
# quality signal than an 8mm error on one that barely moves.
METRIC_REFERENCE_SCALE: Dict[str, float] = {
    "precipitation_mm": 50.0,
    "wind_speed_ms": 15.0,
    "temperature_max_c": 8.0,
    "air_quality_index": 100.0,
}

# Real meteorological/air-quality classification thresholds (IMD / CPCB
# bands) used to count genuine historical "extreme" days directly from
# ingested data -- never a fabricated event log.
#   flood:    IMD "heavy rainfall" day, 64.5-115.5mm/24h
#   cyclone:  IMD gale-force wind threshold
#   drought:  a near-zero-rainfall ("dry") day
#   heatwave: IMD heatwave qualifying threshold for plains regions
#   aqi:      CPCB "Poor" AQI band
EXTREME_EVENT_RULES = {
    "flood": ("precipitation_mm", lambda v: v >= 64.5),
    "cyclone": ("wind_speed_ms", lambda v: v >= 17.2),
    "drought": ("precipitation_mm", lambda v: v <= 1.0),
    "heatwave": ("temperature_max_c", lambda v: v >= 40.0),
    "aqi": ("air_quality_index", lambda v: v >= 200),
}

# Which raw field(s) each disaster/metric prediction actually depends on --
# used to score "missing values" against only the fields that matter for
# THIS prediction, not the whole climate_data row.
RELEVANT_FIELDS_BY_DISASTER: Dict[str, list] = {
    "flood": ["precipitation_mm"],
    "cyclone": ["wind_speed_ms"],
    "drought": ["precipitation_mm", "humidity_pct"],
    "heatwave": ["temperature_max_c"],
    "aqi": ["air_quality_index"],
}

# Documented targets for "full credit" on the coverage factor. Deliberately
# lighter than WMO's 30-year climate-normal convention: this deployment's
# real ingestion window is measured in months/a few years, not decades, and
# claiming a 30-year bar would make every prediction score low coverage
# regardless of how good the data actually is. 5 years / 500 pooled rows is
# a realistic "this model has plenty to work with" bar for this app.
TARGET_TRAINING_YEARS = 5.0
TARGET_SAMPLE_COUNT = 500.0

CONFIDENCE_WEIGHTS = {
    "coverage": 0.25,
    "completeness": 0.20,
    "stability": 0.35,
    "quality": 0.20,
}


def _clip(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, value))


def compute_training_stats_from_frame(df, disaster_key: str) -> Dict[str, Any]:
    """
    Same real span (`training_years`) and real extreme-event count
    (`historical_events`) as `compute_training_stats`, but operating on the
    pooled pandas DataFrame used at training time (see
    app.ml.features.climate_rows_to_frame) rather than a list of ORM row
    objects -- vectorized for the (larger, pooled-across-districts) training
    set.
    """
    if df is None or df.empty or "record_date" not in df.columns:
        return {"training_years": 0.0, "historical_events": 0}

    dates = df["record_date"].dropna()
    training_years = round((dates.max() - dates.min()).days / 365.25, 1) if len(dates) >= 2 else 0.0

    field_name, rule = EXTREME_EVENT_RULES.get(disaster_key, (None, None))
    historical_events = 0
    if field_name and field_name in df.columns:
        series = df[field_name].dropna()
        historical_events = int(series.apply(rule).sum())

    return {"training_years": training_years, "historical_events": historical_events}


def compute_training_stats(records: Sequence[Any], disaster_key: str) -> Dict[str, Any]:
    """
    Real span (`training_years`) and real extreme-event count
    (`historical_events`) directly from the pooled rows a model was trained
    on -- both computed once at training time and cached on TrainedModel
    (see app/ml/risk_models.py), since they describe the shared model, not
    any one district's request.
    """
    dates = [r.record_date for r in records if getattr(r, "record_date", None) is not None]
    training_years = round((max(dates) - min(dates)).days / 365.25, 1) if len(dates) >= 2 else 0.0

    field_name, rule = EXTREME_EVENT_RULES.get(disaster_key, (None, None))
    historical_events = 0
    if field_name:
        for r in records:
            value = getattr(r, field_name, None)
            if value is not None and rule(value):
                historical_events += 1

    return {"training_years": training_years, "historical_events": historical_events}


def completeness_score(records: Sequence[Any], disaster_key: str) -> float:
    """
    Fraction of non-null values, across just the field(s) this prediction
    actually depends on, in THIS district's own recently-fetched rows --
    real per-request data completeness, not a pooled/global average.
    Returns a neutral 0.5 (rather than a confident-looking 1.0 or an
    alarmist 0.0) when there's no basis to judge either way.
    """
    fields = RELEVANT_FIELDS_BY_DISASTER.get(disaster_key, [])
    if not records or not fields:
        return 0.5
    total = 0
    present = 0
    for r in records:
        for f in fields:
            total += 1
            if getattr(r, f, None) is not None:
                present += 1
    return present / total if total else 0.5


def estimate_confidence(
    *,
    n_samples: int,
    r2: Optional[float],
    mae: Optional[float],
    metric: str,
    training_years: float,
    historical_events: int,
    completeness: float,
) -> Dict[str, Any]:
    """
    The single formula every prediction's confidence passes through,
    regardless of disaster type or whether the ML path or the heuristic
    fallback produced the underlying risk score.
    """
    years_score = _clip(training_years / TARGET_TRAINING_YEARS, 0.0, 1.0)
    samples_score = _clip(n_samples / TARGET_SAMPLE_COUNT, 0.0, 1.0)
    coverage_score = (years_score + samples_score) / 2.0

    # No held-out validation was possible (too little data to hold out a
    # slice at all) -> treat as below-neutral, not a free pass at 0.5.
    stability_score = _clip((r2 + 1) / 2.0, 0.0, 1.0) if r2 is not None else 0.3

    reference_scale = METRIC_REFERENCE_SCALE.get(metric, 50.0)
    quality_score = _clip(1.0 - (mae / reference_scale), 0.0, 1.0) if mae is not None else 0.3

    confidence_pct = (
        CONFIDENCE_WEIGHTS["coverage"] * coverage_score
        + CONFIDENCE_WEIGHTS["completeness"] * completeness
        + CONFIDENCE_WEIGHTS["stability"] * stability_score
        + CONFIDENCE_WEIGHTS["quality"] * quality_score
    ) * 100.0
    # Never claim absolute certainty or absolute zero -- a prediction is
    # always somewhere on the spectrum, never categorically unconfident.
    confidence_pct = round(_clip(confidence_pct, 2.0, 98.0), 1)

    return {
        "confidence_pct": confidence_pct,
        "confidence_level": confidence_level_label(confidence_pct),
        "training_years": training_years,
        "historical_events": historical_events,
        "data_availability_pct": round(completeness * 100.0, 1),
        "components": {
            "coverage_pct": round(coverage_score * 100.0, 1),
            "completeness_pct": round(completeness * 100.0, 1),
            "stability_pct": round(stability_score * 100.0, 1),
            "quality_pct": round(quality_score * 100.0, 1),
        },
        "weights": CONFIDENCE_WEIGHTS,
    }
