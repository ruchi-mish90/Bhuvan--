from typing import List

from pydantic import BaseModel

from app.schemas.disaster import DisasterDistrictRisk
from app.schemas.notification import AlertOut


class DashboardMetric(BaseModel):
    label: str
    value: float
    unit: str
    change_pct: float
    trend: str  # up | down | flat


class DashboardOverviewOut(BaseModel):
    total_districts_monitored: int
    active_alerts_count: int
    highest_risk_districts: List[DisasterDistrictRisk]
    metrics: List[DashboardMetric]


class DashboardMetricsOut(BaseModel):
    metrics: List[DashboardMetric]


class DashboardAlertsOut(BaseModel):
    alerts: List[AlertOut]
