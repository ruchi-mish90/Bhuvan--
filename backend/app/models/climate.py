import uuid
from datetime import date as date_
from typing import Optional

from sqlalchemy import Date, Float, ForeignKey, Index, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import TimestampMixin


class ClimateData(Base, TimestampMixin):
    """
    Daily aggregated climate observations per district, sourced primarily
    from NASA POWER (temperature, precipitation, humidity, wind, solar).
    """

    __tablename__ = "climate_data"
    __table_args__ = (
        Index("ix_climate_district_date", "district_id", "record_date", unique=True),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    district_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("districts.id", ondelete="CASCADE"), index=True
    )
    record_date: Mapped[date_] = mapped_column(Date, nullable=False)

    temperature_avg_c: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    temperature_min_c: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    temperature_max_c: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    humidity_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    precipitation_mm: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    wind_speed_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    solar_radiation_kwh_m2: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    air_quality_index: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    source: Mapped[str] = mapped_column(String(50), default="NASA_POWER")

    district: Mapped["District"] = relationship(back_populates="climate_records")
