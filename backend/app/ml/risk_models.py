"""
Pooled, cross-district climate risk / AQI models.

One small gradient-boosted regression model per target metric (rainfall,
wind speed, max temperature, AQI ...), trained on every district's
historical readings pooled together -- a single district rarely accumulates
enough rows on its own for a stable model, but 20+ districts x months of
daily readings does.

Honesty by design:
  - Every trained model reports its own validation MAE and R2 (computed on a
    held-out time slice, never seen during training) alongside its
    prediction. Callers are expected to surface these, not hide them.
  - Every trained model reports `feature_importances`, mapped to
    human-readable factor names, so a risk score comes with a genuine
    "why" (e.g. "recent rainfall trend: 41%, humidity: 22%, ...") instead of
    an opaque number.
  - `missing_signals` (from app.ml.features) is passed straight through so
    the product never implies a fuller sensor/feature set than what this
    deployment actually ingests.
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import joblib
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, r2_score

from app.core.logging import app_logger
from app.ml import confidence as conf
from app.ml import explain
from app.ml import features as feat

ARTIFACT_DIR = Path(__file__).parent / "artifacts"
ARTIFACT_DIR.mkdir(exist_ok=True)

MIN_TRAINING_ROWS = 30  # below this, a fitted model isn't meaningfully better than a historical average
MODEL_MAX_AGE_SECONDS = 6 * 3600  # retrain at most every 6 hours

# Human-readable labels for each raw feature column, used to turn
# `feature_importances_` into an explanation a non-ML person can read.
_FEATURE_LABELS = {
    "sin_doy": "seasonal timing",
    "cos_doy": "seasonal timing",
    "roll_mean_7": "recent 7-day trend",
    "roll_mean_14": "recent 14-day trend",
    "lag_1": "most recent reading",
    "coastal_proximity_score": "coastal proximity",
    "humidity_pct_roll_mean_7": "recent humidity",
    "solar_radiation_kwh_m2_roll_mean_7": "recent solar radiation",
    "wind_speed_ms_roll_mean_7": "recent wind speed",
    "temperature_avg_c_roll_mean_7": "recent average temperature",
}


def _label_for(col: str) -> str:
    return _FEATURE_LABELS.get(col, col)


@dataclass
class TrainedModel:
    model: Optional[GradientBoostingRegressor]
    metric: str
    disaster_key: str
    horizon_days: int
    n_samples: int
    mae: Optional[float]
    r2: Optional[float]
    trained_at: float
    sufficient_data: bool
    feature_columns: list = field(default_factory=list)
    feature_importances: dict = field(default_factory=dict)
    training_years: float = 0.0
    historical_events: int = 0

    def to_metadata_dict(self) -> dict:
        # Merge sin_doy/cos_doy importance into one "seasonal timing" entry
        # and sort descending -- a cleaner explanation than 7 raw columns.
        merged: dict = {}
        for col, imp in self.feature_importances.items():
            label = _label_for(col)
            merged[label] = merged.get(label, 0.0) + imp
        top_factors = [
            {"factor": label, "importance_pct": round(imp * 100, 1)}
            for label, imp in sorted(merged.items(), key=lambda kv: kv[1], reverse=True)
        ]
        return {
            "metric": self.metric,
            "horizon_days": self.horizon_days,
            "n_samples": self.n_samples,
            "mae": round(self.mae, 3) if self.mae is not None else None,
            "r2": round(self.r2, 3) if self.r2 is not None else None,
            "trained_at": self.trained_at,
            "sufficient_data": self.sufficient_data,
            "top_factors": top_factors,
            "missing_signals": feat.MISSING_SIGNALS_BY_DISASTER.get(self.disaster_key, []),
            "training_years": self.training_years,
            "historical_events": self.historical_events,
        }


def _artifact_path(disaster_key: str, horizon_days: int) -> Path:
    return ARTIFACT_DIR / f"{disaster_key}_h{horizon_days}.joblib"


def _meta_path(disaster_key: str, horizon_days: int) -> Path:
    return ARTIFACT_DIR / f"{disaster_key}_h{horizon_days}.meta.json"


def _train_one(
    df: pd.DataFrame,
    metric: str,
    disaster_key: str,
    horizon_days: int,
    extra_columns: list,
    coastal_scores: "dict[str, float] | None",
) -> TrainedModel:
    frame = feat.build_training_frame(df, metric, horizon_days, extra_columns, coastal_scores)
    feature_cols = feat.feature_columns_for_metric(metric, extra_columns, coastal_scores is not None)
    n = len(frame)

    # Real historical-data-coverage facts, computed once from the pooled
    # raw rows (not the post-feature-engineering frame, which drops rows to
    # rolling-window NaNs) -- feeds app.ml.confidence for every prediction
    # this model makes, and is surfaced directly in API responses.
    training_stats = conf.compute_training_stats_from_frame(df, disaster_key)

    if n < MIN_TRAINING_ROWS:
        # Not enough pooled history yet (e.g. right after a fresh seed with
        # only a few days of ingestion). Rather than fit a model that would
        # just be memorizing noise, we report this honestly and the caller
        # falls back to a pure historical-percentile estimate with a
        # correspondingly lower confidence score.
        app_logger.warning(
            f"Only {n} training rows for {disaster_key} h={horizon_days} (need {MIN_TRAINING_ROWS}+); "
            "skipping model fit, will use historical baseline instead."
        )
        return TrainedModel(
            None, metric, disaster_key, horizon_days, n, None, None, time.time(),
            sufficient_data=False, feature_columns=feature_cols,
            training_years=training_stats["training_years"], historical_events=training_stats["historical_events"],
        )

    # Time-based holdout (last 20%) rather than a random split -- for a
    # forecasting model, validating on the most recent slice is the honest
    # measure of "how well would this have predicted the near future",
    # rather than letting it peek at interleaved future rows during training.
    split = max(1, min(int(n * 0.8), n - 1))
    train, val = frame.iloc[:split], frame.iloc[split:]

    X_train, y_train = train[feature_cols], train["target"]
    model = GradientBoostingRegressor(n_estimators=150, max_depth=3, learning_rate=0.08, random_state=42)
    model.fit(X_train, y_train)

    if len(val) >= 5:
        preds = model.predict(val[feature_cols])
        mae = float(mean_absolute_error(val["target"], preds))
        r2 = float(r2_score(val["target"], preds)) if val["target"].nunique() > 1 else None
    else:
        # Too little held out to validate meaningfully; still usable but we
        # say so explicitly rather than reporting a fake/omitted metric.
        mae, r2 = None, None

    importances = dict(zip(feature_cols, model.feature_importances_.tolist()))

    return TrainedModel(
        model, metric, disaster_key, horizon_days, n, mae, r2, time.time(),
        sufficient_data=True, feature_columns=feature_cols, feature_importances=importances,
        training_years=training_stats["training_years"], historical_events=training_stats["historical_events"],
    )


def get_or_train(
    df: pd.DataFrame,
    disaster_key: str,
    horizon_days: int,
    coastal_scores: "dict[str, float] | None" = None,
) -> TrainedModel:
    """Load a cached model if it's fresh enough, otherwise retrain and cache it to disk."""
    metric = feat.METRIC_BY_DISASTER[disaster_key]
    extra_columns = feat.EXTRA_COLUMNS_BY_DISASTER.get(disaster_key, [])
    artifact, meta_file = _artifact_path(disaster_key, horizon_days), _meta_path(disaster_key, horizon_days)

    if artifact.exists() and meta_file.exists():
        try:
            meta = json.loads(meta_file.read_text())
            if time.time() - meta["trained_at"] < MODEL_MAX_AGE_SECONDS:
                model = joblib.load(artifact) if meta["sufficient_data"] else None
                return TrainedModel(
                    model=model,
                    metric=meta["metric"],
                    disaster_key=disaster_key,
                    horizon_days=meta["horizon_days"],
                    n_samples=meta["n_samples"],
                    mae=meta["mae"],
                    r2=meta["r2"],
                    trained_at=meta["trained_at"],
                    sufficient_data=meta["sufficient_data"],
                    feature_columns=meta.get("feature_columns", []),
                    feature_importances=meta.get("feature_importances", {}),
                    training_years=meta.get("training_years", 0.0),
                    historical_events=meta.get("historical_events", 0),
                )
        except Exception as exc:  # noqa: BLE001
            app_logger.warning(f"Could not load cached model {artifact.name}, retraining: {exc}")

    trained = _train_one(df, metric, disaster_key, horizon_days, extra_columns, coastal_scores)
    try:
        if trained.model is not None:
            joblib.dump(trained.model, artifact)
        meta_file.write_text(json.dumps({
            "metric": trained.metric,
            "horizon_days": trained.horizon_days,
            "n_samples": trained.n_samples,
            "mae": trained.mae,
            "r2": trained.r2,
            "trained_at": trained.trained_at,
            "sufficient_data": trained.sufficient_data,
            "feature_columns": trained.feature_columns,
            "feature_importances": trained.feature_importances,
            "training_years": trained.training_years,
            "historical_events": trained.historical_events,
        }))
    except Exception as exc:  # noqa: BLE001
        app_logger.warning(f"Could not persist model artifact for {disaster_key}: {exc}")
    return trained


def predict_metric(trained: TrainedModel, feature_row: pd.DataFrame, historical_mean: float) -> float:
    """Predict the metric value at the model's horizon; falls back to the
    district's own recent average if there wasn't enough data to fit a model."""
    if trained.model is None:
        return historical_mean
    X = feature_row[trained.feature_columns]
    return float(trained.model.predict(X)[0])


def explain_prediction(trained: TrainedModel, feature_row: pd.DataFrame) -> Optional[dict]:
    """
    Per-prediction (local) explanation for this specific district/date's
    forecast -- distinct from `to_metadata_dict()`'s `top_factors`, which is
    the model's GLOBAL average feature importance across all training data.
    This one answers "why did THIS district score 89 today", via an exact
    decomposition of the fitted tree ensemble for this exact input row (see
    app.ml.explain). Returns None when there's no fitted model to explain
    (the heuristic fallback path is explained separately, from its own
    formula weights, by app.ml.explain.explain_heuristic).
    """
    if trained.model is None:
        return None
    return explain.explain_gbr_prediction(
        trained.model,
        feature_row,
        trained.feature_columns,
        trained.disaster_key,
        feat.RISK_DIRECTION.get(trained.disaster_key, "high"),
    )
