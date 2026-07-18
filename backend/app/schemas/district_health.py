import uuid
from datetime import date
from typing import Dict, List, Optional

from pydantic import BaseModel

from app.models.forecast import DisasterType

HealthStatus = str  # "excellent" | "good" | "moderate" | "poor" | "critical"


class DistrictHealthOut(BaseModel):
    district_id: uuid.UUID
    district_name: str
    state: str
    rank: int
    health_score: float  # 0-100, higher = healthier
    health_status: HealthStatus
    temperature_score: float
    air_quality_score: float
    resilience_score: float  # 100 - dominant disaster risk score (from the real ML models)
    alert_score: float  # 100 - active alert penalty
    dominant_risk_type: DisasterType
    dominant_risk_score: float
    active_alerts_count: int
    has_data: bool
    # e.g. {"flood": "ml-gbr-v2", "cyclone": "heuristic-v1-fallback", ...} --
    # which path (trained model vs documented fallback) produced each
    # disaster type's contribution to resilience_score/dominant_risk.
    risk_model_versions: Dict[str, str] = {}


class DistrictHealthListOut(BaseModel):
    generated_at: date
    national_avg_health_score: float
    healthiest_district: Optional[DistrictHealthOut] = None
    most_critical_district: Optional[DistrictHealthOut] = None
    districts: List[DistrictHealthOut]


class DistrictHealthTrendPoint(BaseModel):
    date: date
    health_score: float


class DistrictHealthDetailOut(DistrictHealthOut):
    trend: List[DistrictHealthTrendPoint]
