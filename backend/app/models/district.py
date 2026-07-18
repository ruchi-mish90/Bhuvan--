import uuid
from typing import Optional

from sqlalchemy import Float, Index, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import TimestampMixin


class District(Base, TimestampMixin):
    __tablename__ = "districts"
    __table_args__ = (
        Index("ix_districts_state_name", "state", "name"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(150), index=True, nullable=False)
    state: Mapped[str] = mapped_column(String(150), index=True, nullable=False)
    code: Mapped[str] = mapped_column(String(20), unique=True, index=True, nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    population: Mapped[Optional[int]] = mapped_column(nullable=True)
    area_sq_km: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    geojson_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    climate_records: Mapped[list["ClimateData"]] = relationship(back_populates="district")
    forecast_records: Mapped[list["ForecastData"]] = relationship(back_populates="district")
    alerts: Mapped[list["Alert"]] = relationship(back_populates="district")
    satellite_records: Mapped[list["SatelliteData"]] = relationship(back_populates="district")
