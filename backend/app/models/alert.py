import enum
import uuid

from sqlalchemy import Boolean, Enum, ForeignKey, Index, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import TimestampMixin
from app.models.forecast import DisasterType, RiskLevel


class AlertStatus(str, enum.Enum):
    ACTIVE = "active"
    RESOLVED = "resolved"
    EXPIRED = "expired"


class Alert(Base, TimestampMixin):
    __tablename__ = "alerts"
    __table_args__ = (
        Index("ix_alerts_district_status", "district_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    district_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("districts.id", ondelete="CASCADE"), index=True
    )
    disaster_type: Mapped[DisasterType] = mapped_column(
        Enum(DisasterType, name="disaster_type_enum", values_callable=lambda x: [e.value for e in x]), nullable=False
    )
    severity: Mapped[RiskLevel] = mapped_column(
        Enum(RiskLevel, name="risk_level_enum", values_callable=lambda x: [e.value for e in x]), nullable=False
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[AlertStatus] = mapped_column(
        Enum(AlertStatus, name="alert_status_enum", values_callable=lambda x: [e.value for e in x]), default=AlertStatus.ACTIVE, index=True
    )
    source: Mapped[str] = mapped_column(String(50), default="system")  # system | forecast_engine | manual
    is_broadcast: Mapped[bool] = mapped_column(Boolean, default=False)

    district: Mapped["District"] = relationship(back_populates="alerts")
