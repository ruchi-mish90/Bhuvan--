import uuid

from app.models.notification import NotificationType
from app.schemas.common import TimestampedORMModel


class NotificationOut(TimestampedORMModel):
    id: uuid.UUID
    type: NotificationType
    title: str
    message: str
    is_read: bool


class AlertOut(TimestampedORMModel):
    id: uuid.UUID
    district_id: uuid.UUID
    title: str
    message: str
    status: str
    severity: str
    disaster_type: str
