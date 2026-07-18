"""
Unit tests for app/ml/features.py and app/ml/risk_models.py.

These run without a database -- pure feature engineering and model-fitting
logic against synthetic climate rows built directly in-memory. This exists
specifically because manual smoke-testing during development caught a real
bug here (an inverted train/validation split that silently produced
None for mae/r2 regardless of dataset size) that pure code review missed.
"""
import math
import random
import uuid
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Optional

import pytest

from app.ml import features as feat
from app.ml import risk_models


@dataclass
class FakeClimateRow:
    district_id: uuid.UUID
    record_date: date
    temperature_avg_c: Optional[float]
    temperature_max_c: Optional[float]
    precipitation_mm: Optional[float]
    humidity_pct: Optional[float]
    wind_speed_ms: Optional[float]
    air_quality_index: Optional[float]
    solar_radiation_kwh_m2: Optional[float] = None
    source: str = "NASA_POWER"


def _synthetic_rows(n_districts=4, n_days=150, seed=42):
    rng = random.Random(seed)
    districts = [uuid.uuid4() for _ in range(n_districts)]
    rows = []
    start = date.today() - timedelta(days=n_days)
    for d in districts:
        base_temp = rng.uniform(24, 34)
        base_rain = rng.uniform(2, 8)
        base_wind = rng.uniform(3, 9)
        for i in range(n_days):
            day = start + timedelta(days=i)
            doy = day.timetuple().tm_yday
            seasonal = 5 * math.sin(2 * math.pi * doy / 365)
            rows.append(
                FakeClimateRow(
                    district_id=d,
                    record_date=day,
                    temperature_avg_c=base_temp + seasonal + rng.uniform(-2, 2),
                    temperature_max_c=base_temp + seasonal + rng.uniform(2, 6),
                    precipitation_mm=max(0, base_rain + rng.uniform(-3, 15) * (1 if rng.random() < 0.3 else 0.2)),
                    humidity_pct=rng.uniform(40, 90),
                    wind_speed_ms=max(0, base_wind + rng.uniform(-2, 8)),
                    air_quality_index=rng.uniform(30, 180),
                )
            )
    return rows, districts


@pytest.mark.unit
def test_climate_rows_to_frame_shape():
    rows, _ = _synthetic_rows(n_districts=3, n_days=10)
    df = feat.climate_rows_to_frame(rows)
    assert len(df) == 30
    assert set(df["district_id"].unique()).issubset({str(r.district_id) for r in rows})


@pytest.mark.unit
def test_climate_rows_to_frame_empty_input():
    df = feat.climate_rows_to_frame([])
    assert df.empty


@pytest.mark.unit
def test_add_time_features_cyclical_bounds():
    rows, _ = _synthetic_rows(n_districts=1, n_days=30)
    df = feat.climate_rows_to_frame(rows)
    df = feat.add_time_features(df, "precipitation_mm")
    assert (df["sin_doy"].between(-1, 1)).all()
    assert (df["cos_doy"].between(-1, 1)).all()
    # First row of a district has no prior day, so lag_1 must be NaN there.
    assert df["lag_1"].isna().iloc[0]


@pytest.mark.unit
def test_build_training_frame_drops_incomplete_rows():
    rows, _ = _synthetic_rows(n_districts=2, n_days=50)
    df = feat.climate_rows_to_frame(rows)
    frame = feat.build_training_frame(df, "precipitation_mm", horizon_days=3)
    # No row should have a null feature or target after the drop.
    assert not frame[feat.FEATURE_COLUMNS + ["target"]].isna().any().any()
    # Roughly n_days - horizon per district (minus a little for lag warmup)
    assert len(frame) > 0


@pytest.mark.unit
def test_historical_percentile_monotonic():
    rows, _ = _synthetic_rows(n_districts=2, n_days=100)
    df = feat.climate_rows_to_frame(rows)
    low = feat.historical_percentile(df, "precipitation_mm", 0)
    high = feat.historical_percentile(df, "precipitation_mm", 1000)
    assert low <= 5  # near-zero rainfall should be at/near the bottom
    assert high >= 95  # absurdly high rainfall should be at/near the top


@pytest.mark.unit
def test_historical_percentile_empty_data_returns_neutral():
    import pandas as pd

    assert feat.historical_percentile(pd.DataFrame({"precipitation_mm": []}), "precipitation_mm", 50) == 50.0


@pytest.mark.unit
def test_train_one_reports_honest_validation_metrics_with_enough_data():
    """Regression test for the inverted min()/max() split bug: with 700+
    rows, mae/r2 must actually be computed, not silently None."""
    rows, _ = _synthetic_rows(n_districts=5, n_days=150)
    df = feat.climate_rows_to_frame(rows)
    extra = feat.EXTRA_COLUMNS_BY_DISASTER["flood"]
    trained = risk_models._train_one(df, "precipitation_mm", "flood", horizon_days=3, extra_columns=extra, coastal_scores=None)
    assert trained.sufficient_data is True
    assert trained.mae is not None, "validation MAE should be computed when there's ample holdout data"
    assert trained.r2 is not None, "validation R2 should be computed when there's ample holdout data"
    assert trained.mae >= 0
    assert trained.feature_importances, "feature importances should be populated for an explanation"


@pytest.mark.unit
def test_train_one_insufficient_data_falls_back_honestly():
    rows, _ = _synthetic_rows(n_districts=1, n_days=5)
    df = feat.climate_rows_to_frame(rows)
    extra = feat.EXTRA_COLUMNS_BY_DISASTER["flood"]
    trained = risk_models._train_one(df, "precipitation_mm", "flood", horizon_days=3, extra_columns=extra, coastal_scores=None)
    assert trained.sufficient_data is False
    assert trained.model is None
    assert trained.mae is None
    assert trained.r2 is None


@pytest.mark.unit
def test_predict_metric_falls_back_to_historical_mean_without_model():
    import pandas as pd

    trained = risk_models.TrainedModel(
        model=None, metric="precipitation_mm", disaster_key="flood", horizon_days=3, n_samples=5,
        mae=None, r2=None, trained_at=0.0, sufficient_data=False,
    )
    dummy_row = pd.DataFrame([{c: 0.0 for c in feat.FEATURE_COLUMNS}])
    assert risk_models.predict_metric(trained, dummy_row, historical_mean=42.0) == 42.0


@pytest.mark.unit
def test_coastal_proximity_score_higher_near_coast():
    # Mumbai (coastal) vs. Nagpur (deep inland) -- coastal score should be
    # meaningfully higher for the coastal point.
    mumbai_score = feat.coastal_proximity_score(19.076, 72.877)
    nagpur_score = feat.coastal_proximity_score(21.146, 79.088)
    assert mumbai_score > nagpur_score
    assert 0.0 <= nagpur_score <= 1.0
    assert 0.0 <= mumbai_score <= 1.0


@pytest.mark.unit
@pytest.mark.parametrize(
    "value,expected",
    [(30, "Good"), (80, "Satisfactory"), (150, "Moderate"), (250, "Poor"), (350, "Very Poor"), (450, "Severe")],
)
def test_aqi_category_bands(value, expected):
    assert feat.aqi_category(value) == expected
