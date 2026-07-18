import uuid
from typing import List, Optional

from pydantic import BaseModel


class TrendPoint(BaseModel):
    date: str
    value: float
    sample_count: int


class HistoricalEpisode(BaseModel):
    start_date: str
    end_date: str
    duration_days: int
    peak_value: float
    metric: str


class DateRange(BaseModel):
    start: str
    end: str


class HistoricalTrendsOut(BaseModel):
    district_id: uuid.UUID
    district_name: str
    state: str
    data_available: bool
    record_count: int
    date_range: Optional[DateRange] = None
    resolution: str
    rainfall_trend: List[TrendPoint] = []
    temperature_trend: List[TrendPoint] = []
    aqi_trend: List[TrendPoint] = []
    flood_history: List[HistoricalEpisode] = []
    heatwave_history: List[HistoricalEpisode] = []
    drought_events: List[HistoricalEpisode] = []
    note: str
