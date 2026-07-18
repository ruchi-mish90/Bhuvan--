import uuid
from datetime import date
from typing import List, Optional

from pydantic import BaseModel, ConfigDict

from app.models.forecast import DisasterType, RiskLevel
from app.schemas.common import ORMModel
from app.schemas.aqi import DatasetInfo, ImpactEstimate, ModelMetadata, PredictionExplanation, Recommendation


class ForecastOut(ORMModel):
    model_config = ConfigDict(from_attributes=True, protected_namespaces=())

    id: uuid.UUID
    district_id: uuid.UUID
    disaster_type: DisasterType
    forecast_date: date
    horizon_days: int
    risk_score: float
    risk_level: RiskLevel
    probability_pct: Optional[float] = None
    confidence_pct: Optional[float] = None
    model_version: str


class DisasterDistrictRisk(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    district_id: uuid.UUID
    district_name: str
    state: str
    risk_score: float
    risk_level: RiskLevel
    probability_pct: Optional[float] = None
    confidence_pct: Optional[float] = None
    model_version: str
    model_metadata: ModelMetadata
    explanation: Optional[PredictionExplanation] = None
    impact: Optional[ImpactEstimate] = None
    recommendations: List[Recommendation] = []


class DisasterOverviewOut(BaseModel):
    disaster_type: DisasterType
    generated_at: date
    national_risk_score: float
    high_risk_district_count: int
    dataset_info: Optional[DatasetInfo] = None
    districts: List[DisasterDistrictRisk]
