import uuid
from datetime import date
from typing import List, Optional

from pydantic import BaseModel, ConfigDict


class DatasetInfo(BaseModel):
    source: str
    latest_record_date: str
    days_since_last_update: int


class TopFactor(BaseModel):
    factor: str
    importance_pct: float


class ModelMetadata(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    metric: Optional[str] = None
    horizon_days: Optional[int] = None
    n_samples: Optional[int] = None
    mae: Optional[float] = None
    r2: Optional[float] = None
    sufficient_data: Optional[bool] = None
    top_factors: List[TopFactor] = []
    missing_signals: List[str] = []


class ExplanationFactor(BaseModel):
    """One 'Why?' bullet: a single contributing factor for THIS specific
    prediction (not the model's global average importance -- see
    app.ml.explain for how this is computed and why the two differ)."""

    factor: str
    contribution_pct: float
    direction: str  # "increases_risk" | "decreases_risk" | "neutral"


class ConfidenceComponents(BaseModel):
    """The four independently-computed 0-100 sub-scores that make up
    confidence_pct (see app.ml.confidence) -- exposed so a caller can see
    exactly which factor is dragging confidence down, not just the final
    number."""

    coverage_pct: float
    completeness_pct: float
    stability_pct: float
    quality_pct: float


class PredictionExplanation(BaseModel):
    """Full XAI card contents for one prediction: the risk score, a numeric
    + plain-language confidence level, which computation path produced it,
    the ranked factors behind it, and (when available) the full confidence
    breakdown -- how many years of history and how many real historical
    extreme-event days the underlying model saw, and how complete this
    district's own recent data was. `explanation_method` is one of
    'exact_tree_ensemble_decomposition' (real ML path), 'heuristic_weighted_formula'
    (documented fallback formula), or 'insufficient_data' (no history yet)."""

    model_config = ConfigDict(protected_namespaces=())

    risk_score: float
    confidence_pct: float
    confidence_level: str
    model_version: str
    explanation_method: str
    top_factors: List[ExplanationFactor] = []
    training_years: Optional[float] = None
    historical_events: Optional[int] = None
    data_availability_pct: Optional[float] = None
    confidence_components: Optional[ConfidenceComponents] = None


class ImpactEstimate(BaseModel):
    """Deterministic population-exposure / economic-loss estimate (see
    app.services.impact_estimation) -- the same figures a recommendation's
    reason text cites, never a second independently-computed set."""

    estimated_exposed_population: int
    exposed_population_range: List[int]
    estimated_economic_loss_usd: float
    economic_loss_range_usd: List[float]
    affected_radius_km: float
    district_population: int
    district_area_sq_km: float
    exposure_fraction: float
    infrastructure_risk: Optional[float] = None


class Recommendation(BaseModel):
    """One action from the intelligent recommendation engine (see
    app.services.recommendation_engine) -- `reason` cites the actual risk
    level/population/infrastructure/economic figures that triggered it, so
    it's never a generic canned sentence."""

    id: str
    action: str
    category: str
    priority: str
    reason: str


class AQIDistrictForecast(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    district_id: uuid.UUID
    district_name: str
    state: str
    predicted_aqi: Optional[float] = None
    aqi_category: Optional[str] = None
    model_version: str
    confidence_pct: float
    model_metadata: ModelMetadata
    dataset_info: Optional[DatasetInfo] = None
    explanation: Optional[PredictionExplanation] = None
    impact: Optional[ImpactEstimate] = None
    recommendations: List[Recommendation] = []


class AQIOverviewOut(BaseModel):
    generated_at: date
    horizon_days: int
    districts: List[AQIDistrictForecast]
