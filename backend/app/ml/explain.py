"""
Explainability layer for the risk/AQI models.

Two prediction paths exist in this app (see risk_models.py / disaster_service.py):
  1. A trained GradientBoostingRegressor ("ml-gbr-v2")
  2. A hand-written heuristic formula, used only when there isn't enough
     pooled history yet to train a model ("heuristic-*-fallback")

Both paths get a real, per-prediction "why" here -- never a fabricated one:

For (1), `explain_gbr_prediction` performs an EXACT decomposition of the
fitted tree ensemble for this specific input row. This is the same
principle as the well-known "tree interpreter" technique: a gradient
boosted regressor's prediction is `bias + sum_over_trees(tree(x))`, and each
individual regression tree's output can itself be decomposed exactly by
walking the root-to-leaf decision path taken by `x` and attributing the
value change at each split to whichever feature that split tested on. This
is not an approximation or a sampling-based estimate (unlike, say, KernelSHAP) --
summing the returned per-feature contributions plus the bias reproduces the
model's actual prediction to floating-point precision. That reconstruction
is checked at runtime (`_verify_reconstruction`) and logged if it ever drifts,
so a silent bug here can't quietly turn into a fabricated explanation.

For (2), `explain_heuristic` takes the same sub-scores the heuristic formula
itself already computes (e.g. precipitation deficit, humidity dryness) and
turns their documented, hand-written weights (0.7 / 0.3, etc. -- see
disaster_service._heuristic_score) directly into contribution percentages.
Nothing here is invented at request time; every number traces back either
to the fitted model's own internal structure or to the same weights already
used to compute the heuristic score itself.
"""
from __future__ import annotations

from collections import defaultdict
from typing import Any, Dict, List, Optional, Sequence

import numpy as np
import pandas as pd

from app.core.logging import app_logger

# Human-readable labels for each raw feature column. Kept in sync with
# risk_models._FEATURE_LABELS; duplicated here (rather than imported) only to
# avoid a circular import, since risk_models imports this module.
FEATURE_LABELS = {
    "sin_doy": "Seasonal timing",
    "cos_doy": "Seasonal timing",
    "roll_mean_7": "Recent 7-day trend",
    "roll_mean_14": "Recent 14-day trend",
    "lag_1": "Most recent reading",
    "coastal_proximity_score": "Coastal proximity",
    "humidity_pct_roll_mean_7": "Recent humidity",
    "solar_radiation_kwh_m2_roll_mean_7": "Recent solar radiation",
    "wind_speed_ms_roll_mean_7": "Recent wind speed",
    "temperature_avg_c_roll_mean_7": "Recent average temperature",
}

_RECONSTRUCTION_TOLERANCE = 1e-4


def confidence_level_label(confidence_pct: float) -> str:
    """Deterministic bucketing of a numeric confidence_pct into a plain-language
    category, so the frontend can show a badge ('High Confidence') without
    re-implementing threshold logic client-side and risking drift from the
    backend's own numbers. Three tiers (High/Moderate/Low) rather than five --
    simpler to reason about and to act on ("Low" should always mean "treat
    this number with real caution", not get lost among five shades of it)."""
    if confidence_pct >= 75:
        return "High"
    if confidence_pct >= 45:
        return "Moderate"
    return "Low"


def _tree_path_contributions(tree, x_row: np.ndarray, feature_names: Sequence[str]) -> Dict[str, float]:
    """
    Exact per-feature decomposition of ONE fitted regression tree's output
    for ONE input row.

    Walks the root-to-leaf path scikit-learn's own tree structure would take
    for `x_row` (mirroring `tree.decision_path`/`tree.apply`, but tracking the
    value change at each split rather than only the final leaf value). At
    each internal node, the value at the child node minus the value at the
    current node is attributed to whichever feature that node split on. By
    construction, `sum(contributions.values())` equals
    `tree.predict(x_row) - tree.tree_.value[0][0][0]` (root value) exactly.
    """
    t = tree.tree_
    contributions: Dict[str, float] = defaultdict(float)
    node = 0
    while t.children_left[node] != -1:  # -1 marks a leaf (sklearn's TREE_LEAF)
        feature_idx = t.feature[node]
        threshold = t.threshold[node]
        current_value = t.value[node][0][0]
        go_left = x_row[feature_idx] <= threshold
        child = t.children_left[node] if go_left else t.children_right[node]
        child_value = t.value[child][0][0]
        contributions[feature_names[feature_idx]] += float(child_value - current_value)
        node = child
    return dict(contributions)


def _verify_reconstruction(bias: float, contributions: Dict[str, float], actual_prediction: float) -> None:
    reconstructed = bias + sum(contributions.values())
    if abs(reconstructed - actual_prediction) > _RECONSTRUCTION_TOLERANCE:
        app_logger.warning(
            "Explanation reconstruction drifted from the model's actual prediction "
            f"(reconstructed={reconstructed:.4f}, actual={actual_prediction:.4f}). "
            "Explanation percentages below may not perfectly reflect this prediction."
        )


def explain_gbr_prediction(
    model,
    feature_row: pd.DataFrame,
    feature_columns: List[str],
    disaster_key: str,
    risk_direction: str,
    top_n: int = 5,
) -> Optional[Dict[str, Any]]:
    """
    Real, per-prediction explanation for a fitted GradientBoostingRegressor.

    `risk_direction` is "high" (a high projected value = high risk, e.g.
    flood/cyclone/heatwave/aqi) or "low" (a LOW projected value = high risk,
    e.g. drought's rainfall metric) -- see app.ml.features.RISK_DIRECTION.
    This only flips the sign used to label a factor as increasing/decreasing
    RISK; it never changes the underlying numeric contribution.
    """
    if model is None or feature_row is None or feature_row.empty:
        return None

    X = feature_row[feature_columns]
    x_row = X.iloc[0].to_numpy(dtype=float)

    raw_contributions: Dict[str, float] = defaultdict(float)
    learning_rate = model.learning_rate
    n_estimators = model.estimators_.shape[0]
    for stage in range(n_estimators):
        tree = model.estimators_[stage, 0]
        for feat_name, value in _tree_path_contributions(tree, x_row, feature_columns).items():
            raw_contributions[feat_name] += learning_rate * value

    # init_ is the boosting model's own bias estimator (by default, the
    # training-set mean); .predict() gives this exact sample's bias term,
    # which is correct regardless of which init estimator sklearn picked.
    bias = float(model.init_.predict(X)[0])
    actual_prediction = float(model.predict(X)[0])
    _verify_reconstruction(bias, raw_contributions, actual_prediction)

    # Merge sin_doy/cos_doy into one "Seasonal timing" bucket -- same
    # human-facing simplification used for the model's global feature
    # importances (risk_models.TrainedModel.to_metadata_dict).
    merged: Dict[str, float] = defaultdict(float)
    for col, value in raw_contributions.items():
        merged[FEATURE_LABELS.get(col, col)] += value

    invert = risk_direction == "low"
    total_abs = sum(abs(v) for v in merged.values())
    if total_abs == 0:
        return {
            "method": "exact_tree_ensemble_decomposition",
            "baseline_value": round(bias, 3),
            "predicted_value": round(actual_prediction, 3),
            "factors": [],
        }

    ranked = sorted(merged.items(), key=lambda kv: abs(kv[1]), reverse=True)[:top_n]
    factors = []
    for label, value in ranked:
        signed_for_risk = -value if invert else value
        factors.append({
            "factor": label,
            "contribution_pct": round(abs(value) / total_abs * 100, 1),
            "direction": (
                "increases_risk" if signed_for_risk > 1e-9
                else "decreases_risk" if signed_for_risk < -1e-9
                else "neutral"
            ),
        })

    return {
        "method": "exact_tree_ensemble_decomposition",
        "baseline_value": round(bias, 3),
        "predicted_value": round(actual_prediction, 3),
        "factors": factors,
    }


def explain_heuristic(disaster_key: str, weighted_components: Dict[str, float]) -> Optional[Dict[str, Any]]:
    """
    Builds the same factors/percentage shape as `explain_gbr_prediction`, but
    for the hand-written heuristic fallback formulas in disaster_service.py.

    `weighted_components` must already be the DOCUMENTED weight applied to
    each sub-score (e.g. {"Rainfall deficit": precip_deficit_score * 0.7,
    "Low humidity": dryness_score * 0.3} for drought) -- i.e. the exact terms
    that are summed to produce the heuristic score, not a fresh estimate.
    """
    total = sum(weighted_components.values())
    if total <= 0:
        return {
            "method": "heuristic_weighted_formula",
            "baseline_value": 0.0,
            "predicted_value": 0.0,
            "factors": [],
        }
    factors = [
        {
            "factor": label,
            "contribution_pct": round(value / total * 100, 1),
            "direction": "increases_risk" if value > 0 else "neutral",
        }
        for label, value in sorted(weighted_components.items(), key=lambda kv: kv[1], reverse=True)
        if value > 0
    ]
    return {
        "method": "heuristic_weighted_formula",
        "baseline_value": 0.0,
        "predicted_value": round(total, 3),
        "factors": factors,
    }


def build_explanation(
    risk_score: float,
    confidence_pct: float,
    model_version: str,
    decomposition: Optional[Dict[str, Any]],
    confidence_report: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Assembles the final API-facing explanation block: risk score,
    confidence (numeric + labeled), the top contributing factors, and (when
    supplied) the full confidence breakdown from app.ml.confidence --
    training data coverage, historical event count, and data availability --
    matching the product's 'Risk Score / Confidence / Why?' card format."""
    factors = decomposition["factors"] if decomposition else []
    block = {
        "risk_score": round(risk_score, 1),
        "confidence_pct": round(confidence_pct, 1),
        "confidence_level": confidence_level_label(confidence_pct),
        "model_version": model_version,
        "explanation_method": decomposition["method"] if decomposition else "insufficient_data",
        "top_factors": factors,
    }
    if confidence_report:
        block["training_years"] = confidence_report.get("training_years")
        block["historical_events"] = confidence_report.get("historical_events")
        block["data_availability_pct"] = confidence_report.get("data_availability_pct")
        block["confidence_components"] = confidence_report.get("components")
    return block
