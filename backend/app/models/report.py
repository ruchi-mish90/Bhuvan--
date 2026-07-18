import enum
import uuid
from typing import Optional

from sqlalchemy import Enum, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import TimestampMixin


class ReportStatus(str, enum.Enum):
    PENDING = "pending"
    GENERATING = "generating"
    READY = "ready"
    FAILED = "failed"


class ReportType(str, enum.Enum):
    DISTRICT_SUMMARY = "district_summary"
    DISASTER_RISK = "disaster_risk"
    CLIMATE_TREND = "climate_trend"
    CUSTOM = "custom"


class Report(Base, TimestampMixin):
    __tablename__ = "reports"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    district_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("districts.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    report_type: Mapped[ReportType] = mapped_column(
        Enum(ReportType, name="report_type_enum", values_callable=lambda x: [e.value for e in x]), default=ReportType.CUSTOM
    )
    status: Mapped[ReportStatus] = mapped_column(
        Enum(ReportStatus, name="report_status_enum", values_callable=lambda x: [e.value for e in x]), default=ReportStatus.PENDING, index=True
    )
    parameters: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON string
    file_url: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)  # Supabase storage path
    file_format: Mapped[str] = mapped_column(String(10), default="pdf")
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    user: Mapped[Optional["User"]] = relationship(back_populates="reports")
