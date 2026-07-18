import uuid
from datetime import date as date_
from typing import Optional

from sqlalchemy import Date, Enum, Float, ForeignKey, Index, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
import enum

from app.core.database import Base
from app.models.mixins import TimestampMixin


class DisasterType(str, enum.Enum):
    FLOOD = "flood"
    CYCLONE = "cyclone"
    DROUGHT = "drought"
    HEATWAVE = "heatwave"


class RiskLevel(str, enum.Enum):
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"
    SEVERE = "severe"


class ForecastData(Base, TimestampMixin):
    """
    Model output / prediction dataset: risk score per district, per
    disaster type, per forecast horizon date.
    """

    __tablename__ = "forecast_data"
    __table_args__ = (
        Index(
            "ix_forecast_district_type_date",
            "district_id",
            "disaster_type",
            "forecast_date",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    district_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("districts.id", ondelete="CASCADE"), index=True
    )
    disaster_type: Mapped[DisasterType] = mapped_column(
        Enum(DisasterType, name="disaster_type_enum", values_callable=lambda x: [e.value for e in x]), nullable=False, index=True
    )
    forecast_date: Mapped[date_] = mapped_column(Date, nullable=False)
    horizon_days: Mapped[int] = mapped_column(default=7)

    risk_score: Mapped[float] = mapped_column(Float, nullable=False)  # 0-100
    risk_level: Mapped[RiskLevel] = mapped_column(
        Enum(RiskLevel, name="risk_level_enum", values_callable=lambda x: [e.value for e in x]), nullable=False
    )
    probability_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    confidence_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    model_version: Mapped[str] = mapped_column(String(50), default="v1.0")
    contributing_factors: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)  # JSON string

    district: Mapped["District"] = relationship(back_populates="forecast_records")
