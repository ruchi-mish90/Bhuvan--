import uuid
from datetime import date, timedelta
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.district import District
from app.models.forecast import DisasterType, RiskLevel
from app.repositories.alert_repository import AlertRepository
from app.repositories.climate_repository import ClimateRepository
from app.repositories.district_repository import DistrictRepository
from app.services.disaster_service import DisasterService
from app.ml import features as feat

# Penalty (points off a 100 base) applied per active alert, by severity.
_SEVERITY_PENALTY = {
    RiskLevel.LOW: 4.0,
    RiskLevel.MODERATE: 9.0,
    RiskLevel.HIGH: 18.0,
    RiskLevel.SEVERE: 30.0,
}

# Ordered highest-threshold-first; first match wins.
_HEALTH_BANDS = [
    (80.0, "excellent"),
    (65.0, "good"),
    (50.0, "moderate"),
    (30.0, "poor"),
]


def _status_from_score(score: float) -> str:
    for threshold, label in _HEALTH_BANDS:
        if score >= threshold:
            return label
    return "critical"


class DistrictHealthService:
    """
    Composite 0-100 'climate health' score per district (higher = healthier),
    blending:
      - recent temperature comfort and air quality (from climate_data)
      - real ML-model disaster-risk exposure for the *current* snapshot,
        delegated to DisasterService (the same pooled gradient-boosted
        models used by the /disaster endpoints), so this feature and the
        disaster risk pages never disagree on what "high risk" means
      - currently active alerts

    The 30-day trend sparkline still uses the lightweight, documented
    heuristic formulas below -- that's a legitimate simplification for a
    historical descriptive chart (there's no "model inference" for what a
    district's risk looked like on each of the last 30 days without
    retraining 30 separate models), not a stand-in for the current-risk
    prediction, which now always comes from the real models.
    """

    WINDOW_DAYS = 14
    TREND_DAYS = 30

    def __init__(self, session: AsyncSession):
        self.session = session
        self.district_repo = DistrictRepository(session)
        self.climate_repo = ClimateRepository(session)
        self.alert_repo = AlertRepository(session)
        self.disaster_service = DisasterService(session)

    async def _ml_risk_scores(self) -> dict:
        """{disaster_type: {district_id: score_result}} using the real,
        trained pooled models.

        Fetches districts + full climate history ONCE and reuses them across
        all 4 disaster types, instead of each one independently re-querying
        the database and rebuilding the pooled feature DataFrame -- that
        4x-redundant work is what made this endpoint slow enough to time
        out once real historical data was backfilled.
        """
        districts = await self.district_repo.list(limit=1000)
        all_history = await self.climate_repo.get_all_history()
        pooled_df = feat.climate_rows_to_frame(all_history)

        results = {}
        for disaster_type in DisasterType:
            results[disaster_type] = await self.disaster_service.score_all_districts(
                disaster_type, districts=districts, all_history=all_history, pooled_df=pooled_df
            )
        return results

    # ---- component scorers (mirrors DisasterService's heuristics) ----

    @staticmethod
    def _temperature_score(temp_values: list) -> float:
        if not temp_values:
            return 60.0  # neutral default when no data yet
        avg = sum(temp_values) / len(temp_values)
        if 18 <= avg <= 30:
            return 100.0
        deviation = (18 - avg) if avg < 18 else (avg - 30)
        return max(0.0, 100.0 - deviation * 6.0)

    @staticmethod
    def _air_quality_score(aqi_values: list) -> float:
        if not aqi_values:
            return 60.0
        avg_aqi = sum(aqi_values) / len(aqi_values)
        return max(0.0, min(100.0, 100.0 - avg_aqi / 5.0))

    @staticmethod
    def _flood_risk(precip_values: list) -> float:
        total = sum(precip_values) if precip_values else 0.0
        return min(100.0, (total / 300) * 100)

    @staticmethod
    def _drought_risk(precip_values: list, humidity_values: list) -> float:
        total = sum(precip_values) if precip_values else 0.0
        avg_humidity = sum(humidity_values) / len(humidity_values) if humidity_values else 50.0
        precip_deficit = max(0.0, (20 - total) / 20 * 100)
        dryness = max(0.0, (40 - avg_humidity) / 40 * 100) if avg_humidity < 40 else 0.0
        return min(100.0, precip_deficit * 0.7 + dryness * 0.3)

    @staticmethod
    def _cyclone_risk(wind_values: list) -> float:
        max_wind = max(wind_values) if wind_values else 0.0
        return min(100.0, (max_wind / 32) * 100)

    @staticmethod
    def _heatwave_risk(temp_max_values: list) -> float:
        avg_max = sum(temp_max_values) / len(temp_max_values) if temp_max_values else 30.0
        return max(0.0, min(100.0, (avg_max - 35) / 10 * 100))

    async def _active_alerts_by_district(self) -> dict:
        active = await self.alert_repo.get_active(limit=1000)
        grouped: dict = {}
        for a in active:
            grouped.setdefault(a.district_id, []).append(a)
        return grouped

    async def _score_window(self, rows: list) -> dict:
        temp_avg = [r.temperature_avg_c for r in rows if r.temperature_avg_c is not None]
        temp_max = [r.temperature_max_c for r in rows if r.temperature_max_c is not None]
        aqi = [r.air_quality_index for r in rows if r.air_quality_index is not None]
        precip = [r.precipitation_mm for r in rows if r.precipitation_mm is not None]
        humidity = [r.humidity_pct for r in rows if r.humidity_pct is not None]
        wind = [r.wind_speed_ms for r in rows if r.wind_speed_ms is not None]

        temperature_score = self._temperature_score(temp_avg)
        air_quality_score = self._air_quality_score(aqi)

        risks = {
            "flood": self._flood_risk(precip),
            "cyclone": self._cyclone_risk(wind),
            "drought": self._drought_risk(precip, humidity),
            "heatwave": self._heatwave_risk(temp_max),
        }
        dominant_risk_type, dominant_risk_score = max(risks.items(), key=lambda kv: kv[1])
        resilience_score = 100.0 - dominant_risk_score

        return {
            "temperature_score": round(temperature_score, 1),
            "air_quality_score": round(air_quality_score, 1),
            "resilience_score": round(resilience_score, 1),
            "dominant_risk_type": dominant_risk_type,
            "dominant_risk_score": round(dominant_risk_score, 1),
        }

    def _current_risks_from_ml(self, district_id: uuid.UUID, ml_scores: dict) -> tuple:
        """Pull each disaster type's *real* model score (or its honestly-
        labeled heuristic fallback, if a model wasn't trainable yet) for one
        district out of the batch results DisasterService already computed."""
        risks = {}
        model_versions = {}
        for disaster_type, by_district in ml_scores.items():
            key = disaster_type.value
            result = by_district.get(district_id)
            risks[key] = result["score"] if result else 0.0
            model_versions[key] = result["model_version"] if result else "unavailable"
        return risks, model_versions

    async def _score_one(self, district: District, active_alerts_by_district: dict, ml_scores: dict) -> dict:
        history = await self.climate_repo.get_history(
            district.id, date.today() - timedelta(days=self.WINDOW_DAYS), date.today()
        )
        temp_avg = [r.temperature_avg_c for r in history if r.temperature_avg_c is not None]
        aqi = [r.air_quality_index for r in history if r.air_quality_index is not None]
        temperature_score = round(self._temperature_score(temp_avg), 1)
        air_quality_score = round(self._air_quality_score(aqi), 1)

        risks, model_versions = self._current_risks_from_ml(district.id, ml_scores)
        dominant_risk_type, dominant_risk_score = max(risks.items(), key=lambda kv: kv[1])
        resilience_score = round(100.0 - dominant_risk_score, 1)

        district_alerts = active_alerts_by_district.get(district.id, [])
        alert_penalty = sum(_SEVERITY_PENALTY.get(a.severity, 8.0) for a in district_alerts)
        alert_score = max(0.0, 100.0 - alert_penalty)

        climate_component = (temperature_score + air_quality_score) / 2
        health_score = round(
            climate_component * 0.4 + resilience_score * 0.4 + alert_score * 0.2, 1
        )
        health_score = max(0.0, min(100.0, health_score))

        return {
            "district": district,
            "health_score": health_score,
            "health_status": _status_from_score(health_score),
            "alert_score": round(alert_score, 1),
            "active_alerts_count": len(district_alerts),
            "has_data": bool(history),
            "temperature_score": temperature_score,
            "air_quality_score": air_quality_score,
            "resilience_score": resilience_score,
            "dominant_risk_type": dominant_risk_type,
            "dominant_risk_score": round(dominant_risk_score, 1),
            "risk_model_versions": model_versions,
        }

    async def list_health(self, state: Optional[str] = None) -> list[dict]:
        districts = (
            await self.district_repo.list_by_state(state)
            if state
            else await self.district_repo.list(limit=1000)
        )
        alerts_by_district = await self._active_alerts_by_district()
        ml_scores = await self._ml_risk_scores()
        results = [await self._score_one(d, alerts_by_district, ml_scores) for d in districts]
        results.sort(key=lambda r: r["health_score"])
        for idx, r in enumerate(results, start=1):
            r["rank"] = idx
        return results

    async def get_health_detail(self, district_id: uuid.UUID) -> Optional[dict]:
        district = await self.district_repo.get(district_id)
        if not district:
            return None

        alerts_by_district = await self._active_alerts_by_district()
        ml_scores = await self._ml_risk_scores()
        current = await self._score_one(district, alerts_by_district, ml_scores)
        current["rank"] = 0  # rank is only meaningful in the list context

        history = await self.climate_repo.get_history(
            district_id, date.today() - timedelta(days=self.TREND_DAYS), date.today()
        )
        by_date = {r.record_date: r for r in history}

        trend = []
        for offset in range(self.TREND_DAYS - 1, -1, -1):
            day = date.today() - timedelta(days=offset)
            window_rows = [
                by_date[d] for d in by_date if 0 <= (day - d).days < self.WINDOW_DAYS
            ]
            if not window_rows:
                continue
            window = await self._score_window(window_rows)
            day_score = round(
                ((window["temperature_score"] + window["air_quality_score"]) / 2) * 0.5
                + window["resilience_score"] * 0.5,
                1,
            )
            trend.append({"date": day, "health_score": max(0.0, min(100.0, day_score))})

        return {**current, "trend": trend}
