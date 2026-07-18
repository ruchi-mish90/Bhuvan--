import enum
import uuid
from typing import Optional

from sqlalchemy import Enum, Float, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import TimestampMixin
from app.models.forecast import DisasterType


class SimulationStatus(str, enum.Enum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class Simulation(Base, TimestampMixin):
    __tablename__ = "simulations"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    district_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("districts.id", ondelete="CASCADE"), index=True
    )
    disaster_type: Mapped[DisasterType] = mapped_column(
        Enum(DisasterType, name="disaster_type_enum", values_callable=lambda x: [e.value for e in x]), nullable=False
    )
    parameters: Mapped[str] = mapped_column(Text, nullable=False)  # JSON string of input params
    status: Mapped[SimulationStatus] = mapped_column(
        Enum(SimulationStatus, name="simulation_status_enum", values_callable=lambda x: [e.value for e in x]),
        default=SimulationStatus.QUEUED,
        index=True,
    )
    progress_pct: Mapped[float] = mapped_column(Float, default=0.0)
    result: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON string of output
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    celery_task_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    user: Mapped[Optional["User"]] = relationship(back_populates="simulations")
