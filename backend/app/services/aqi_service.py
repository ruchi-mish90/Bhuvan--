import uuid
from datetime import date, timedelta
from typing import Optional, Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from app.ml import confidence as conf
from app.ml import explain as xai
from app.ml import features as feat
from app.ml import risk_models
from app.repositories.climate_repository import ClimateRepository
from app.repositories.district_repository import DistrictRepository
from app.services import impact_estimation
from app.services import recommendation_engine as rec
from app.services.disaster_service import _risk_level_from_score

DISASTER_KEY = "aqi"
# CPCB "Very Poor" band (>=300) is treated as the 100-risk-score ceiling for
# recommendation purposes -- a documented linear scaling, not a fitted value.
AQI_RISK_SCORE_CEILING = 300.0


def _aqi_risk_score(predicted_aqi: float) -> float:
    return round(min(100.0, max(0.0, predicted_aqi / AQI_RISK_SCORE_CEILING * 100.0)), 1)


def _heuristic_aqi(history) -> Optional[float]:
    """Fallback: plain recent average AQI when there isn't enough pooled
    history yet to fit a model. Same honesty pattern as DisasterService."""
    values = [r.air_quality_index for r in history if r.air_quality_index is not None]
    if not values:
        return None
    return sum(values) / len(values)


class AQIService:
    """
    Predicts AQI at a forecast horizon per district using the same pooled,
    cross-district gradient-boosted regression engine as the disaster risk
    models (app/ml/risk_models.py), trained on air_quality_index plus
    humidity/wind/temperature covariates. Outputs a predicted AQI value, its
    CPCB category (Good/Satisfactory/.../Severe), a confidence score derived
    from held-out validation R2, and a feature-importance explanation.
    """

    def __init__(self, session: AsyncSession):
        self.session = session
        self.climate_repo = ClimateRepository(session)
        self.district_repo = DistrictRepository(session)

    async def _dataset_freshness(self, all_history) -> Optional[dict]:
        if not all_history:
            return None
        latest_row = max(all_history, key=lambda r: r.record_date)
        return {
            "source": latest_row.source or "NASA_POWER",
            "latest_record_date": latest_row.record_date.isoformat(),
            "days_since_last_update": (date.today() - latest_row.record_date).days,
        }

    async def _score_all(self, horizon_days: int) -> tuple[dict, Optional[dict]]:
        metric = feat.METRIC_BY_DISASTER[DISASTER_KEY]
        extra_columns = feat.EXTRA_COLUMNS_BY_DISASTER.get(DISASTER_KEY, [])

        districts = await self.district_repo.list(limit=1000)
        all_history = await self.climate_repo.get_all_history()
        pooled_df = feat.climate_rows_to_frame(all_history)
        dataset_info = await self._dataset_freshness(all_history)

        trained = risk_models.get_or_train(pooled_df, DISASTER_KEY, horizon_days) if not pooled_df.empty else None

        results: dict[uuid.UUID, dict] = {}
        for district in districts:
            district_id = district.id
            fallback_history = [
                r for r in all_history
                if r.district_id == district_id and r.record_date >= date.today() - timedelta(days=14)
            ]

            if trained is not None and trained.sufficient_data:
                district_df = pooled_df[pooled_df["district_id"] == str(district_id)]
                historical_mean = (
                    float(district_df[metric].dropna().mean()) if district_df[metric].notna().any() else 50.0
                )
                feature_row = feat.latest_feature_row(pooled_df, str(district_id), metric, extra_columns)
                if feature_row is not None:
                    predicted_aqi = risk_models.predict_metric(trained, feature_row, historical_mean)
                    predicted_aqi = max(0.0, predicted_aqi)
                    completeness = conf.completeness_score(fallback_history, DISASTER_KEY)
                    confidence_report = conf.estimate_confidence(
                        n_samples=trained.n_samples,
                        r2=trained.r2,
                        mae=trained.mae,
                        metric=metric,
                        training_years=trained.training_years,
                        historical_events=trained.historical_events,
                        completeness=completeness,
                    )
                    confidence_pct = confidence_report["confidence_pct"]
                    decomposition = risk_models.explain_prediction(trained, feature_row)
                    aqi_risk_score = _aqi_risk_score(predicted_aqi)
                    impact = impact_estimation.estimate_impact(
                        DISASTER_KEY, aqi_risk_score, district.population, district.area_sq_km, confidence_pct
                    )
                    population_density = (district.population / district.area_sq_km) if district.population and district.area_sq_km else 0.0
                    infrastructure_risk = rec.estimate_infrastructure_risk_proxy(DISASTER_KEY, aqi_risk_score, population_density)
                    impact["infrastructure_risk"] = infrastructure_risk
                    rec_ctx = rec.RecommendationContext(
                        disaster_type=DISASTER_KEY,
                        risk_score=aqi_risk_score,
                        risk_level=_risk_level_from_score(aqi_risk_score).value,
                        affected_population=impact["estimated_exposed_population"],
                        district_population=district.population or 0,
                        infrastructure_risk=infrastructure_risk,
                        economic_loss_usd=impact["estimated_economic_loss_usd"],
                        confidence_pct=confidence_pct,
                    )
                    results[district_id] = {
                        "district": district,
                        "predicted_aqi": round(predicted_aqi, 1),
                        "aqi_category": feat.aqi_category(predicted_aqi),
                        "model_version": "ml-gbr-v2",
                        "confidence_pct": confidence_pct,
                        "model_metadata": trained.to_metadata_dict(),
                        "dataset_info": dataset_info,
                        "impact": impact,
                        "recommendations": rec.generate_recommendations(rec_ctx),
                        "explanation": xai.build_explanation(
                            predicted_aqi, confidence_pct, "ml-gbr-v2", decomposition, confidence_report
                        ),
                    }
                    continue

            fallback_value = _heuristic_aqi(fallback_history)
            # Single-factor, honest explanation for the fallback: this path is
            # literally just an average of recent readings, so that IS the
            # whole "why" -- no sub-components exist to break down further.
            fallback_decomposition = (
                {
                    "method": "heuristic_weighted_formula",
                    "baseline_value": 0.0,
                    "predicted_value": round(fallback_value, 1),
                    "factors": [{"factor": "Recent AQI trend (14-day average)", "contribution_pct": 100.0, "direction": "increases_risk"}],
                }
                if fallback_value is not None
                else None
            )
            fallback_completeness = conf.completeness_score(fallback_history, DISASTER_KEY)
            fallback_confidence_report = conf.estimate_confidence(
                n_samples=trained.n_samples if trained is not None else 0,
                r2=None,
                mae=None,
                metric=metric,
                training_years=trained.training_years if trained is not None else 0.0,
                historical_events=trained.historical_events if trained is not None else 0,
                completeness=fallback_completeness,
            )
            fallback_confidence_pct = fallback_confidence_report["confidence_pct"] if fallback_value is not None else 0.0
            fallback_impact = None
            fallback_recommendations: list = []
            if fallback_value is not None:
                fallback_aqi_risk_score = _aqi_risk_score(fallback_value)
                fallback_impact = impact_estimation.estimate_impact(
                    DISASTER_KEY, fallback_aqi_risk_score, district.population, district.area_sq_km, fallback_confidence_pct
                )
                fallback_density = (district.population / district.area_sq_km) if district.population and district.area_sq_km else 0.0
                fallback_infra = rec.estimate_infrastructure_risk_proxy(DISASTER_KEY, fallback_aqi_risk_score, fallback_density)
                fallback_impact["infrastructure_risk"] = fallback_infra
                fallback_ctx = rec.RecommendationContext(
                    disaster_type=DISASTER_KEY,
                    risk_score=fallback_aqi_risk_score,
                    risk_level=_risk_level_from_score(fallback_aqi_risk_score).value,
                    affected_population=fallback_impact["estimated_exposed_population"],
                    district_population=district.population or 0,
                    infrastructure_risk=fallback_infra,
                    economic_loss_usd=fallback_impact["estimated_economic_loss_usd"],
                    confidence_pct=fallback_confidence_pct,
                )
                fallback_recommendations = rec.generate_recommendations(fallback_ctx)
            results[district_id] = {
                "district": district,
                "predicted_aqi": round(fallback_value, 1) if fallback_value is not None else None,
                "aqi_category": feat.aqi_category(fallback_value) if fallback_value is not None else None,
                "model_version": "heuristic-recent-average-fallback",
                "confidence_pct": fallback_confidence_pct,
                "model_metadata": trained.to_metadata_dict() if trained is not None else {"sufficient_data": False},
                "dataset_info": dataset_info,
                "impact": fallback_impact,
                "recommendations": fallback_recommendations,
                "explanation": (
                    xai.build_explanation(
                        fallback_value, fallback_confidence_pct, "heuristic-recent-average-fallback",
                        fallback_decomposition, fallback_confidence_report
                    )
                    if fallback_value is not None
                    else None
                ),
            }
        return results, dataset_info

    async def list_forecasts(self, horizon_days: int = 3) -> Sequence[dict]:
        results, _ = await self._score_all(horizon_days)
        return list(results.values())

    async def get_forecast(self, district_id: uuid.UUID, horizon_days: int = 3) -> Optional[dict]:
        results, _ = await self._score_all(horizon_days)
        return results.get(district_id)
