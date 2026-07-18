"""
Data-driven climate scenario simulation engine.

Replaces the earlier random-number placeholder. Every number this produces
traces back to either (a) a value read from the database, (b) a prediction
from a model trained on that data with honestly-reported validation error,
or (c) a documented assumption listed in the `assumptions` block of the
result -- nothing here is invented at request time.

What this is NOT: a physical hydrological/atmospheric simulation (that would
require boundary-condition weather model input this app doesn't have access
to). It's a statistical scenario tool: "given this district's real recent
and historical climate data, and a user-specified stress scenario, what does
a simple trained model + transparent exposure assumptions suggest the risk
and impact could look like" -- with honestly reported uncertainty throughout.
"""
from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any, Dict, List

from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.geo.india_boundaries import fetch_district_boundary
from app.integrations.osm.overpass_client import fetch_infrastructure
from app.ml import explain as xai
from app.ml import features as feat
from app.ml import risk_models
from app.models.district import District
from app.repositories.climate_repository import ClimateRepository
from app.repositories.district_repository import DistrictRepository
from app.services import impact_estimation
from app.services import recommendation_engine as rec
from app.services.disaster_service import _risk_level_from_score

HORIZON_CAP_DAYS = 14  # don't extrapolate the model further than this regardless of requested duration


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlambda / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def _ordinal(n: int) -> str:
    if 11 <= (n % 100) <= 13:
        return f"{n}th"
    return f"{n}{ {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th') }"


class SimulationEngine:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.climate_repo = ClimateRepository(session)
        self.district_repo = DistrictRepository(session)

    async def run_scenario(
        self,
        district_id,
        disaster_type: str,
        intensity: float,
        duration_hours: float,
    ) -> Dict[str, Any]:
        district = await self.district_repo.get(district_id)
        if district is None:
            raise ValueError(f"District {district_id} not found")

        intensity = max(0.0, min(1.0, float(intensity)))
        horizon_days = max(1, min(HORIZON_CAP_DAYS, round(duration_hours / 24) or 1))
        metric = feat.METRIC_BY_DISASTER[disaster_type]
        extra_columns = feat.EXTRA_COLUMNS_BY_DISASTER.get(disaster_type, [])

        # Pooled cross-district history trains the model; this district's own
        # recent rows build the live feature row we predict from.
        all_history = await self.climate_repo.get_all_history()
        pooled_df = feat.climate_rows_to_frame(all_history)

        coastal_scores = None
        if disaster_type == "cyclone":
            all_districts = await self.district_repo.list(limit=1000)
            coastal_scores = {
                str(d.id): feat.coastal_proximity_score(d.latitude, d.longitude)
                for d in all_districts
                if d.latitude is not None and d.longitude is not None
            }

        trained = risk_models.get_or_train(pooled_df, disaster_type, horizon_days, coastal_scores)

        district_df = pooled_df[pooled_df["district_id"] == str(district.id)] if not pooled_df.empty else pooled_df
        historical_mean = float(district_df[metric].dropna().mean()) if not district_df.empty and district_df[metric].notna().any() else 0.0

        feature_row = (
            feat.latest_feature_row(pooled_df, str(district.id), metric, extra_columns, coastal_scores)
            if not pooled_df.empty
            else None
        )
        if feature_row is not None:
            projected_value = risk_models.predict_metric(trained, feature_row, historical_mean)
            recent_14d_mean = float(feature_row["roll_mean_14"].iloc[0])
        else:
            # No history at all for this district yet (e.g. ingestion never
            # run) -- degrade gracefully to a neutral mid-range estimate
            # rather than crashing the simulation.
            projected_value = historical_mean
            recent_14d_mean = historical_mean

        baseline_percentile = feat.historical_percentile(pooled_df, metric, projected_value) if not pooled_df.empty else 50.0
        # baseline_percentile is the raw "where does this projected value
        # fall in the metric's own historical distribution" (kept as-is for
        # the informational `historical_percentile` field below). The actual
        # RISK score must account for direction: flood/cyclone/heatwave/aqi
        # treat a high percentile as high risk, but drought is the inverse
        # (low rainfall percentile = high drought risk) -- see
        # app.ml.features.RISK_DIRECTION. Without this, a drought scenario
        # and a flood scenario for the same district would score identically
        # off the same rainfall percentile.
        baseline_risk_score = feat.risk_score_from_percentile(disaster_type, baseline_percentile)

        # Blend the data-driven baseline with the user's manual scenario
        # intensity. intensity=0.5 leaves the model's own projection
        # untouched; intensity>0.5 stress-tests a worse-than-projected
        # scenario, intensity<0.5 a milder one. This is a deliberate,
        # documented scenario-adjustment formula, not hidden inside a score.
        scenario_multiplier = 0.5 + intensity  # ranges 0.5x .. 1.5x
        scenario_risk_score = max(0.0, min(100.0, baseline_risk_score * scenario_multiplier))
        risk_level = _risk_level_from_score(scenario_risk_score)

        confidence_pct, confidence_explanation = self._compute_confidence(trained, intensity, baseline_risk_score, scenario_risk_score)

        impact = self._estimate_impact(district, disaster_type, scenario_risk_score, confidence_pct)
        # Baseline = what the model itself projects with no manual stress
        # adjustment (intensity=0.5, i.e. scenario_multiplier=1.0). Computed
        # alongside the user's chosen scenario so the UI can show a genuine
        # "baseline vs. your scenario" comparison rather than just one number.
        baseline_level = _risk_level_from_score(baseline_risk_score)
        baseline_impact = self._estimate_impact(district, disaster_type, baseline_risk_score, confidence_pct)

        contributing_factors = self._contributing_factors(metric, projected_value, recent_14d_mean, historical_mean, baseline_percentile, duration_hours)
        risk_level_key = risk_level.value if hasattr(risk_level, "value") else risk_level

        population_density = (district.population / district.area_sq_km) if district.population and district.area_sq_km else 0.0
        infrastructure_risk = rec.estimate_infrastructure_risk_proxy(disaster_type, scenario_risk_score, population_density)
        impact["infrastructure_risk"] = infrastructure_risk
        recommendation_ctx = rec.RecommendationContext(
            disaster_type=disaster_type,
            risk_score=scenario_risk_score,
            risk_level=risk_level_key,
            affected_population=impact["estimated_exposed_population"],
            district_population=district.population or 0,
            infrastructure_risk=infrastructure_risk,
            economic_loss_usd=impact["estimated_economic_loss_usd"],
            confidence_pct=confidence_pct,
        )
        recommendations = rec.generate_recommendations(recommendation_ctx)
        gis = await self._build_gis_layer(district, impact["affected_radius_km"])

        feature_importance = self._extract_feature_importance(trained)
        explanation = self._build_explanation(trained, feature_row, disaster_type, scenario_risk_score, confidence_pct)

        return {
            "engine_version": "sim-engine-v1-ml",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "data_sources": [
                "NASA POWER (temperature, rainfall, humidity, wind, solar radiation)",
                "OpenAQ (air quality index, when OPENAQ_API_KEY is configured)",
                "This platform's seeded district population/area (Census-derived reference data)",
                "OpenStreetMap Overpass API (nearby hospitals, shelters, roads, rivers)",
                "udit-001/india-maps-data (real district boundary geometry)",
            ],
            "district": {"id": str(district.id), "name": district.name, "state": district.state},
            "disaster_type": disaster_type,
            "scenario_inputs": {"intensity": intensity, "duration_hours": duration_hours, "horizon_days": horizon_days},
            "predicted_risk_index": round(scenario_risk_score, 1),
            "risk_level": risk_level_key,
            "probability_pct": round(scenario_risk_score, 1),
            "confidence_pct": confidence_pct,
            "confidence_explanation": confidence_explanation,
            "projection": {
                "metric": metric,
                "projected_value": round(projected_value, 2),
                "district_historical_mean": round(historical_mean, 2) if historical_mean else None,
                "historical_percentile": baseline_percentile,
            },
            "scenario_comparison": {
                "baseline": {
                    "predicted_risk_index": round(baseline_risk_score, 1),
                    "risk_level": baseline_level.value if hasattr(baseline_level, "value") else baseline_level,
                    "estimated_exposed_population": baseline_impact["estimated_exposed_population"],
                    "estimated_economic_loss_usd": baseline_impact["estimated_economic_loss_usd"],
                    "description": "The model's own projection with no manual stress adjustment (intensity=0.5).",
                },
                "your_scenario": {
                    "predicted_risk_index": round(scenario_risk_score, 1),
                    "risk_level": risk_level_key,
                    "estimated_exposed_population": impact["estimated_exposed_population"],
                    "estimated_economic_loss_usd": impact["estimated_economic_loss_usd"],
                    "description": f"Your chosen intensity ({intensity:.2f}) applied as a stress multiplier on the baseline.",
                },
            },
            "impact": impact,
            "feature_importance": feature_importance,
            "explanation": explanation,
            "contributing_factors": contributing_factors,
            "recommendations": recommendations,
            "gis": gis,
            "model_metadata": {
                **trained.to_metadata_dict(),
                "model_type": "GradientBoostingRegressor (scikit-learn)" if trained.model is not None else "Historical baseline (no model fit)",
                "data_coverage": await self._data_coverage_summary(),
            },
            "assumptions": {
                "exposure_fraction_at_max_risk": impact_estimation.EXPOSURE_FRACTION_AT_MAX_RISK[disaster_type],
                "assumed_economic_loss_per_affected_person_usd": impact_estimation.ASSUMED_ECONOMIC_LOSS_PER_AFFECTED_PERSON_USD[disaster_type],
                "economic_assumption_sources": impact_estimation.ECONOMIC_ASSUMPTION_SOURCES,
                "note": (
                    "Impact figures are planning-level estimates derived from real district "
                    "population/area and a documented exposure-fraction assumption, not a "
                    "precise per-building damage assessment. The economic loss-per-person figure "
                    "is anchored to a real cited study (see economic_assumption_sources), not "
                    "invented. Risk score is a statistical projection from historical + recent "
                    "climate data, not a guarantee of future conditions."
                ),
            },
        }

    def _compute_confidence(self, trained, intensity: float, baseline_risk_score: float, scenario_risk_score: float) -> tuple[float, str]:
        # Start from how good the model itself measured out to be.
        if trained.r2 is not None:
            model_confidence = max(0.0, min(1.0, (trained.r2 + 1) / 2))  # r2 can be negative; clip into 0..1
        elif trained.sufficient_data:
            model_confidence = 0.55  # trained but couldn't validate (too little holdout data)
        else:
            model_confidence = 0.35  # fell back to historical mean, no model fit at all

        # More pooled training rows -> more confidence, with diminishing returns.
        data_volume_confidence = min(1.0, math.log10(max(trained.n_samples, 1) + 1) / 3.0)

        # The further the user's manual scenario pushes away from the
        # model's own data-driven baseline, the more this is a "what-if"
        # exercise rather than a forecast -- confidence should reflect that.
        deviation = abs(scenario_risk_score - baseline_risk_score) / 100.0
        scenario_confidence = max(0.0, 1.0 - deviation)

        combined = 0.5 * model_confidence + 0.25 * data_volume_confidence + 0.25 * scenario_confidence
        pct = round(max(5.0, min(95.0, combined * 100)), 1)  # never claim 0% or 100%

        if intensity in (0.0, 1.0) or abs(intensity - 0.5) > 0.3:
            note = "manually stress-tested well beyond the model's own data-driven baseline"
        else:
            note = "close to the model's own data-driven baseline projection"
        explanation = (
            f"Based on model validation quality ({'R²=' + str(round(trained.r2, 2)) if trained.r2 is not None else 'unvalidated'}), "
            f"{trained.n_samples} historical training samples, and this scenario being {note}."
        )
        return pct, explanation

    def _estimate_impact(self, district: District, disaster_type: str, risk_score: float, confidence_pct: float) -> Dict[str, Any]:
        return impact_estimation.estimate_impact(
            disaster_type, risk_score, district.population, district.area_sq_km, confidence_pct
        )

    def _extract_feature_importance(self, trained) -> List[Dict[str, Any]]:
        """
        Real explainability: scikit-learn's GradientBoostingRegressor exposes
        its own learned feature_importances_ directly -- this reports the
        actual trained model's weights, not a fabricated or generic
        explanation. Empty when there was no model to fit (falls back to
        historical baseline instead).
        """
        if trained.model is None:
            return []
        labels = {
            "sin_doy": "Seasonal position (time of year, sine component)",
            "cos_doy": "Seasonal position (time of year, cosine component)",
            "roll_mean_7": "7-day rolling average",
            "roll_mean_14": "14-day rolling average",
            "lag_1": "Previous day's reading",
            "coastal_proximity_score": "Coastal proximity",
            "humidity_pct_roll_mean_7": "Recent humidity (7-day avg)",
            "solar_radiation_kwh_m2_roll_mean_7": "Recent solar radiation (7-day avg)",
            "wind_speed_ms_roll_mean_7": "Recent wind speed (7-day avg)",
            "temperature_avg_c_roll_mean_7": "Recent average temperature (7-day avg)",
        }
        importances = trained.model.feature_importances_
        ranked = sorted(zip(trained.feature_columns, importances), key=lambda x: x[1], reverse=True)
        return [
            {"feature": name, "label": labels.get(name, name), "importance": round(float(score), 4)}
            for name, score in ranked
        ]

    def _build_explanation(
        self,
        trained,
        feature_row,
        disaster_type: str,
        scenario_risk_score: float,
        confidence_pct: float,
    ) -> Dict[str, Any]:
        """
        The 'Risk Score / Confidence / Why?' XAI card for this scenario run,
        built the same way as the disaster/AQI endpoints (see app.ml.explain)
        so the frontend can render one shared component everywhere. Unlike
        `_extract_feature_importance` above (the model's global average
        importance across ALL training data), this is an exact decomposition
        for THIS district's THIS feature row -- the real driver behind this
        specific scenario's projected value, before the user's manual
        intensity multiplier is applied on top.
        """
        if trained.model is not None and feature_row is not None:
            decomposition = risk_models.explain_prediction(trained, feature_row)
            model_version = "ml-gbr-v2"
        else:
            decomposition = None
            model_version = "heuristic-historical-baseline"
        return xai.build_explanation(scenario_risk_score, confidence_pct, model_version, decomposition)

    async def _data_coverage_summary(self) -> Dict[str, Any]:
        """Real date range and district count actually backing the current
        pooled model, for the Model Transparency panel -- not a static claim."""
        all_history = await self.climate_repo.get_all_history()
        if not all_history:
            return {"date_range": None, "districts_covered": 0}
        dates = [r.record_date for r in all_history]
        district_ids = {r.district_id for r in all_history}
        return {
            "date_range": {"earliest": min(dates).isoformat(), "latest": max(dates).isoformat()},
            "districts_covered": len(district_ids),
            "total_readings": len(all_history),
        }

    def _contributing_factors(self, metric: str, projected_value: float, recent_14d_mean: float, historical_mean: float, percentile: float, duration_hours: float) -> List[str]:
        unit = {"precipitation_mm": "mm", "wind_speed_ms": "m/s", "temperature_max_c": "°C"}.get(metric, "")
        metric_label = {"precipitation_mm": "Rainfall", "wind_speed_ms": "Wind speed", "temperature_max_c": "Max temperature"}.get(metric, metric)

        factors = [
            f"{metric_label} projected at {projected_value:.1f}{unit} over the scenario horizon, "
            f"the {_ordinal(round(percentile))} percentile of all historically observed readings.",
        ]
        if historical_mean:
            delta_pct = ((projected_value - historical_mean) / historical_mean * 100) if historical_mean else 0
            direction = "above" if delta_pct >= 0 else "below"
            factors.append(f"{abs(delta_pct):.0f}% {direction} this district's own historical average of {historical_mean:.1f}{unit}.")
        if recent_14d_mean:
            factors.append(f"Recent 14-day observed average: {recent_14d_mean:.1f}{unit}.")
        factors.append(f"Scenario duration: {duration_hours:.0f} hours.")
        return factors

    async def _build_gis_layer(self, district: District, radius_km: float) -> Dict[str, Any]:
        """
        Real GeoJSON, layered:
          1. The district's real administrative boundary (when the lookup
             succeeds), sourced from public India district geometry -- shown
             separately from and never confused with...
          2. ...the estimated affected-radius circle, which is explicitly
             labeled as a model-derived estimate, not an official boundary.
          3. Real nearby districts (from this app's own seeded data) within
             that radius, flagged as secondary exposure.
          4. Real nearby critical infrastructure (hospitals, shelters),
             roads, and rivers from OpenStreetMap -- empty categories mean
             OSM has no mapped features there, never a fabricated fallback.
        """
        steps = 48
        coords = []
        for i in range(steps + 1):
            angle = 2 * math.pi * i / steps
            dlat = (radius_km / 111.0) * math.sin(angle)
            dlon = (radius_km / (111.0 * math.cos(math.radians(district.latitude)))) * math.cos(angle) if district.latitude != 90 else 0
            coords.append([district.longitude + dlon, district.latitude + dlat])

        all_districts = await self.district_repo.list(limit=1000)
        secondary = []
        for d in all_districts:
            if d.id == district.id:
                continue
            dist_km = _haversine_km(district.latitude, district.longitude, d.latitude, d.longitude)
            if dist_km <= radius_km:
                secondary.append({
                    "id": str(d.id),
                    "name": d.name,
                    "state": d.state,
                    "distance_km": round(dist_km, 1),
                    "latitude": d.latitude,
                    "longitude": d.longitude,
                })

        features = [
            {
                "type": "Feature",
                "properties": {"kind": "estimated_affected_radius", "district": district.name, "radius_km": radius_km,
                               "note": "Model-derived estimate, not an official boundary"},
                "geometry": {"type": "Polygon", "coordinates": [coords]},
            },
            {
                "type": "Feature",
                "properties": {"kind": "epicenter", "district": district.name},
                "geometry": {"type": "Point", "coordinates": [district.longitude, district.latitude]},
            },
        ]

        real_boundary = await fetch_district_boundary(district.state, district.name)
        boundary_source = None
        if real_boundary is not None:
            features.append({
                "type": "Feature",
                "properties": {"kind": "real_district_boundary", "district": district.name,
                               "source": "udit-001/india-maps-data (community-curated, CC BY 4.0)"},
                "geometry": real_boundary.get("geometry", {}),
            })
            boundary_source = "udit-001/india-maps-data"

        infrastructure = await fetch_infrastructure(district.latitude, district.longitude, radius_km or 10.0)

        return {
            "type": "FeatureCollection",
            "features": features,
            "real_boundary_available": real_boundary is not None,
            "boundary_source": boundary_source,
            "secondary_exposure_districts": secondary,
            "infrastructure": infrastructure,
            "infrastructure_source": "OpenStreetMap Overpass API (community-mapped; coverage varies by area)",
        }
