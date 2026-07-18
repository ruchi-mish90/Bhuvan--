import json
import uuid
from datetime import date, timedelta
from typing import Optional, Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from app.ml import confidence as conf
from app.ml import explain as xai
from app.ml import features as feat
from app.ml import risk_models
from app.models.district import District
from app.models.forecast import DisasterType, ForecastData, RiskLevel
from app.repositories.climate_repository import ClimateRepository
from app.repositories.district_repository import DistrictRepository
from app.repositories.forecast_repository import ForecastRepository
from app.services import impact_estimation
from app.services import recommendation_engine as rec


def _risk_level_from_score(score: float) -> RiskLevel:
    if score >= 75:
        return RiskLevel.SEVERE
    if score >= 50:
        return RiskLevel.HIGH
    if score >= 25:
        return RiskLevel.MODERATE
    return RiskLevel.LOW


def _heuristic_score_components(disaster_type: DisasterType, history) -> dict:
    """
    The actual weighted terms each heuristic formula sums to produce its
    score, keyed by a human-readable factor label. This is the single
    source of truth for the heuristic score AND its explanation -- both
    `_heuristic_score` and `app.ml.explain.explain_heuristic` consume these
    same numbers, so the "why" can never drift from the score it explains.
    """
    precip = [r.precipitation_mm for r in history if r.precipitation_mm is not None]
    temp_max = [r.temperature_max_c for r in history if r.temperature_max_c is not None]
    wind = [r.wind_speed_ms for r in history if r.wind_speed_ms is not None]
    humidity = [r.humidity_pct for r in history if r.humidity_pct is not None]

    if disaster_type == DisasterType.FLOOD:
        total_precip = sum(precip) if precip else 0
        return {"14-day total rainfall": min(100.0, (total_precip / 300) * 100)}  # 300mm/14days ~ saturation
    elif disaster_type == DisasterType.CYCLONE:
        max_wind = max(wind) if wind else 0
        return {"Peak wind speed": min(100.0, (max_wind / 32) * 100)}  # 32 m/s ~ severe cyclonic storm
    elif disaster_type == DisasterType.DROUGHT:
        total_precip = sum(precip) if precip else 0
        avg_humidity = sum(humidity) / len(humidity) if humidity else 50
        precip_deficit_score = max(0.0, (20 - total_precip) / 20 * 100)
        dryness_score = max(0.0, (40 - avg_humidity) / 40 * 100) if avg_humidity < 40 else 0
        return {
            "Rainfall deficit": precip_deficit_score * 0.7,
            "Low humidity": dryness_score * 0.3,
        }
    elif disaster_type == DisasterType.HEATWAVE:
        avg_max_temp = sum(temp_max) / len(temp_max) if temp_max else 30
        return {"Sustained high max temperature": min(100.0, max(0.0, (avg_max_temp - 35) / 10 * 100))}
    return {}


def _heuristic_score(disaster_type: DisasterType, history) -> float:
    """
    Transparent, hand-written fallback formula. Used only when there isn't
    enough pooled historical data yet to train a meaningful regression model
    (see app/ml/risk_models.py's MIN_TRAINING_ROWS threshold) -- e.g. right
    after a fresh deployment before any backfill has run. Kept deliberately
    simple and documented rather than removed, since a graceful, labeled
    fallback is better than the endpoint failing outright on a new deployment.
    The score is just the sum of the same weighted components used for the
    "why" explanation (see `_heuristic_score_components` above), capped to
    100 since the compound (drought) formula's two terms could otherwise
    push slightly past it.
    """
    components = _heuristic_score_components(disaster_type, history)
    return min(100.0, sum(components.values()))


class DisasterService:
    """
    Computes a data-driven risk score (0-100) per disaster type.

    Primary path: a pooled, cross-district gradient-boosted regression model
    (app/ml/risk_models.py), trained on this app's real ingested climate
    history plus (for cyclone) a real geometric coastal-proximity feature,
    converted to a risk score via historical percentile ranking. Reports
    honest validation MAE/R2, training sample count, and a feature-importance
    explanation alongside every forecast.

    Fallback path (clearly labeled, not hidden): when there's too little
    pooled history to train a meaningful model, falls back to a documented
    hand-written heuristic formula rather than failing outright.
    """

    def __init__(self, session: AsyncSession):
        self.session = session
        self.climate_repo = ClimateRepository(session)
        self.district_repo = DistrictRepository(session)
        self.forecast_repo = ForecastRepository(session)

    async def get_overview(self, disaster_type: DisasterType, limit: int = 50) -> Sequence[ForecastData]:
        return await self.forecast_repo.get_latest_by_type(disaster_type, limit)

    @staticmethod
    def _coastal_scores(districts: Sequence[District]) -> dict:
        return {
            str(d.id): feat.coastal_proximity_score(d.latitude, d.longitude)
            for d in districts
            if d.latitude is not None and d.longitude is not None
        }

    async def _dataset_freshness(self, all_history) -> Optional[dict]:
        if not all_history:
            return None
        latest_row = max(all_history, key=lambda r: r.record_date)
        return {
            "source": latest_row.source or "NASA_POWER",
            "latest_record_date": latest_row.record_date.isoformat(),
            "days_since_last_update": (date.today() - latest_row.record_date).days,
        }

    @staticmethod
    def _impact_and_recommendations(disaster_key: str, score: float, district: District, confidence_pct: float) -> tuple:
        """
        Shared by both the ML and heuristic paths (and by both score_district
        and score_all_districts) so a district's recommendations are always
        derived from the exact same population/economic figures shown
        elsewhere in the same response -- never a second, independently
        estimated set of numbers.
        """
        impact = impact_estimation.estimate_impact(
            disaster_key, score, district.population, district.area_sq_km, confidence_pct
        )
        population_density = (district.population / district.area_sq_km) if district.population and district.area_sq_km else 0.0
        infrastructure_risk = rec.estimate_infrastructure_risk_proxy(disaster_key, score, population_density)
        impact["infrastructure_risk"] = infrastructure_risk

        risk_level_key = _risk_level_from_score(score).value
        ctx = rec.RecommendationContext(
            disaster_type=disaster_key,
            risk_score=score,
            risk_level=risk_level_key,
            affected_population=impact["estimated_exposed_population"],
            district_population=district.population or 0,
            infrastructure_risk=infrastructure_risk,
            economic_loss_usd=impact["estimated_economic_loss_usd"],
            confidence_pct=confidence_pct,
        )
        recommendations = rec.generate_recommendations(ctx)
        return impact, recommendations

    async def score_district(
        self, district_id: uuid.UUID, disaster_type: DisasterType, horizon_days: int = 7
    ) -> dict:
        """
        Returns a dict with score, model_version, confidence_pct,
        model_metadata (incl. top_factors explanation + missing_signals),
        dataset_info (source/freshness), impact (population/economic
        exposure), and recommendations (generated from THIS prediction's
        actual risk level, population exposure, infrastructure risk, and
        economic impact -- see app.services.recommendation_engine) -- rich
        enough for the API/UI to be fully transparent about which path
        produced the number, how current the underlying data is, and what
        to actually do about it.
        """
        district = await self.district_repo.get(district_id)
        if district is None:
            raise ValueError(f"District {district_id} not found")
        history = await self.climate_repo.get_history(
            district_id, date.today() - timedelta(days=14), date.today()
        )
        disaster_key = disaster_type.value if hasattr(disaster_type, "value") else disaster_type
        metric = feat.METRIC_BY_DISASTER[disaster_key]

        all_history = await self.climate_repo.get_all_history()
        pooled_df = feat.climate_rows_to_frame(all_history)
        dataset_info = await self._dataset_freshness(all_history)

        coastal_scores = None
        if disaster_key == "cyclone":
            districts = await self.district_repo.list(limit=1000)
            coastal_scores = self._coastal_scores(districts)

        trained = (
            risk_models.get_or_train(pooled_df, disaster_key, horizon_days, coastal_scores)
            if not pooled_df.empty
            else None
        )

        if trained is not None and trained.sufficient_data:
            extra_columns = feat.EXTRA_COLUMNS_BY_DISASTER.get(disaster_key, [])
            district_df = pooled_df[pooled_df["district_id"] == str(district_id)]
            historical_mean = float(district_df[metric].dropna().mean()) if district_df[metric].notna().any() else 0.0
            feature_row = feat.latest_feature_row(pooled_df, str(district_id), metric, extra_columns, coastal_scores)
            if feature_row is not None:
                projected_value = risk_models.predict_metric(trained, feature_row, historical_mean)
                raw_percentile = feat.historical_percentile(pooled_df, metric, projected_value)
                score = feat.risk_score_from_percentile(disaster_key, raw_percentile)
                completeness = conf.completeness_score(history, disaster_key)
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
                impact, recommendations = self._impact_and_recommendations(disaster_key, score, district, confidence_pct)
                return {
                    "score": round(score, 2),
                    "model_version": "ml-gbr-v2",
                    "confidence_pct": confidence_pct,
                    "model_metadata": trained.to_metadata_dict(),
                    "dataset_info": dataset_info,
                    "impact": impact,
                    "recommendations": recommendations,
                    "explanation": xai.build_explanation(
                        score, confidence_pct, "ml-gbr-v2", decomposition, confidence_report
                    ),
                }

        # Fall back to the heuristic -- explicitly labeled as such in
        # model_version so the API/UI never implies ML was used when it wasn't.
        score = _heuristic_score(disaster_type, history) if history else 0.0
        heuristic_decomposition = xai.explain_heuristic(
            disaster_key, _heuristic_score_components(disaster_type, history) if history else {}
        )
        fallback_completeness = conf.completeness_score(history, disaster_key)
        fallback_confidence_report = conf.estimate_confidence(
            n_samples=trained.n_samples if trained is not None else 0,
            r2=None,
            mae=None,
            metric=metric,
            training_years=trained.training_years if trained is not None else 0.0,
            historical_events=trained.historical_events if trained is not None else 0,
            completeness=fallback_completeness,
        )
        fallback_confidence_pct = fallback_confidence_report["confidence_pct"]
        fallback_impact, fallback_recommendations = self._impact_and_recommendations(
            disaster_key, score, district, fallback_confidence_pct
        )
        return {
            "score": round(score, 2),
            "model_version": "heuristic-v1-fallback",
            "confidence_pct": fallback_confidence_pct,
            "model_metadata": trained.to_metadata_dict() if trained is not None else {"sufficient_data": False},
            "dataset_info": dataset_info,
            "impact": fallback_impact,
            "recommendations": fallback_recommendations,
            "explanation": xai.build_explanation(
                score, fallback_confidence_pct, "heuristic-v1-fallback", heuristic_decomposition, fallback_confidence_report
            ),
        }

    async def score_all_districts(
        self,
        disaster_type: DisasterType,
        horizon_days: int = 7,
        *,
        pooled_df=None,
        districts: Optional[Sequence[District]] = None,
        all_history: Optional[Sequence] = None,
    ) -> dict[uuid.UUID, dict]:
        """
        Batch version of score_district: trains the pooled model once and
        scores every district against it, instead of re-fetching/re-training
        per district. Used by the overview endpoint and by
        DistrictHealthService so the two features never disagree.

        Accepts pre-fetched `pooled_df`/`districts`/`all_history` so a caller
        that needs to score *multiple* disaster types in one request (like
        DistrictHealthService, which checks all 4) can fetch the climate
        history and build the feature frame ONCE and reuse it, instead of
        re-querying the database and rebuilding the same DataFrame 4 times
        over. This is what previously made /district-health slow enough to
        time out once real historical data was backfilled -- redundant
        re-fetching, not the model training itself.
        """
        disaster_key = disaster_type.value if hasattr(disaster_type, "value") else disaster_type
        metric = feat.METRIC_BY_DISASTER[disaster_key]
        extra_columns = feat.EXTRA_COLUMNS_BY_DISASTER.get(disaster_key, [])

        if districts is None:
            districts = await self.district_repo.list(limit=1000)
        if all_history is None:
            all_history = await self.climate_repo.get_all_history()
        if pooled_df is None:
            pooled_df = feat.climate_rows_to_frame(all_history)
        dataset_info = await self._dataset_freshness(all_history)

        coastal_scores = self._coastal_scores(districts) if disaster_key == "cyclone" else None
        trained = (
            risk_models.get_or_train(pooled_df, disaster_key, horizon_days, coastal_scores)
            if not pooled_df.empty
            else None
        )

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
                    float(district_df[metric].dropna().mean()) if district_df[metric].notna().any() else 0.0
                )
                feature_row = feat.latest_feature_row(pooled_df, str(district_id), metric, extra_columns, coastal_scores)
                if feature_row is not None:
                    projected_value = risk_models.predict_metric(trained, feature_row, historical_mean)
                    raw_percentile = feat.historical_percentile(pooled_df, metric, projected_value)
                    score = feat.risk_score_from_percentile(disaster_key, raw_percentile)
                    completeness = conf.completeness_score(fallback_history, disaster_key)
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
                    impact, recommendations = self._impact_and_recommendations(disaster_key, score, district, confidence_pct)
                    results[district_id] = {
                        "score": round(score, 2),
                        "model_version": "ml-gbr-v2",
                        "confidence_pct": confidence_pct,
                        "model_metadata": trained.to_metadata_dict(),
                        "dataset_info": dataset_info,
                        "impact": impact,
                        "recommendations": recommendations,
                        "explanation": xai.build_explanation(
                            score, confidence_pct, "ml-gbr-v2", decomposition, confidence_report
                        ),
                    }
                    continue

            score = _heuristic_score(disaster_type, fallback_history) if fallback_history else 0.0
            heuristic_decomposition = xai.explain_heuristic(
                disaster_key, _heuristic_score_components(disaster_type, fallback_history) if fallback_history else {}
            )
            fallback_completeness = conf.completeness_score(fallback_history, disaster_key)
            fallback_confidence_report = conf.estimate_confidence(
                n_samples=trained.n_samples if trained is not None else 0,
                r2=None,
                mae=None,
                metric=metric,
                training_years=trained.training_years if trained is not None else 0.0,
                historical_events=trained.historical_events if trained is not None else 0,
                completeness=fallback_completeness,
            )
            fallback_confidence_pct = fallback_confidence_report["confidence_pct"]
            fallback_impact, fallback_recommendations = self._impact_and_recommendations(
                disaster_key, score, district, fallback_confidence_pct
            )
            results[district_id] = {
                "score": round(score, 2),
                "model_version": "heuristic-v1-fallback",
                "confidence_pct": fallback_confidence_pct,
                "model_metadata": trained.to_metadata_dict() if trained is not None else {"sufficient_data": False},
                "dataset_info": dataset_info,
                "impact": fallback_impact,
                "recommendations": fallback_recommendations,
                "explanation": xai.build_explanation(
                    score, fallback_confidence_pct, "heuristic-v1-fallback", heuristic_decomposition, fallback_confidence_report
                ),
            }
        return results

    async def generate_forecast_for_district(
        self, district_id: uuid.UUID, disaster_type: DisasterType, horizon_days: int = 7
    ) -> ForecastData:
        result = await self.score_district(district_id, disaster_type, horizon_days)
        level = _risk_level_from_score(result["score"])
        model_metadata_json = json.dumps({
            "model_metadata": result["model_metadata"],
            "dataset_info": result["dataset_info"],
            "explanation": result.get("explanation"),
        })
        if len(model_metadata_json) > 1000:
            # Column is capped at 1000 chars; keep this from ever raising a
            # DB error over a metadata blob that's meant to be informational.
            # Prioritise the per-prediction "why" (what a person actually reads)
            # over the rest of the model metadata.
            explanation = result.get("explanation") or {}
            trimmed = {
                "top_factors": explanation.get("top_factors", [])[:3],
                "confidence_level": explanation.get("confidence_level"),
                "sufficient_data": result["model_metadata"].get("sufficient_data"),
                "dataset_info": result["dataset_info"],
                "model_version": result["model_version"],
            }
            model_metadata_json = json.dumps(trimmed)
            if len(model_metadata_json) > 1000:
                model_metadata_json = json.dumps({"model_version": result["model_version"]})

        forecast = await self.forecast_repo.create(
            district_id=district_id,
            disaster_type=disaster_type,
            forecast_date=date.today() + timedelta(days=horizon_days),
            horizon_days=horizon_days,
            risk_score=result["score"],
            risk_level=level,
            probability_pct=min(99.0, result["score"]),
            confidence_pct=result["confidence_pct"],
            model_version=result["model_version"],
            contributing_factors=model_metadata_json,
        )
        return forecast
