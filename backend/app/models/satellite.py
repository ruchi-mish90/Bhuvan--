import uuid
from datetime import date as date_
from typing import Optional

from sqlalchemy import Date, Float, ForeignKey, Index, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import TimestampMixin


class SatelliteData(Base, TimestampMixin):
    """
    Satellite imagery / layer metadata sourced from NASA GIBS, FIRMS
    (fire hotspots) and ISRO Bhuvan.
    """

    __tablename__ = "satellite_data"
    __table_args__ = (
        Index("ix_satellite_district_date", "district_id", "capture_date"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    district_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("districts.id", ondelete="SET NULL"), nullable=True, index=True
    )
    capture_date: Mapped[date_] = mapped_column(Date, nullable=False, index=True)
    layer_type: Mapped[str] = mapped_column(String(100), nullable=False)  # e.g. MODIS_Terra, FIRMS_Fires
    image_url: Mapped[str] = mapped_column(String(1000), nullable=False)
    thumbnail_url: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    bounding_box: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)  # "minLon,minLat,maxLon,maxLat"
    resolution_m: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    provider: Mapped[str] = mapped_column(String(50), default="NASA_GIBS")  # NASA_GIBS | NASA_FIRMS | ISRO_BHUVAN
    cloud_cover_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    district: Mapped[Optional["District"]] = relationship(back_populates="satellite_records")
