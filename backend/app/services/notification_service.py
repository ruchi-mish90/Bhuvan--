import uuid
from typing import Optional, Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.notification import Notification, NotificationType
from app.repositories.notification_repository import NotificationRepository


class NotificationService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.notification_repo = NotificationRepository(session)

    async def list_for_user(self, user_id: uuid.UUID) -> Sequence[Notification]:
        return await self.notification_repo.list_for_user(user_id)

    async def create_and_broadcast(
        self,
        title: str,
        message: str,
        type_: NotificationType,
        user_id: Optional[uuid.UUID] = None,
        related_entity_id: Optional[uuid.UUID] = None,
        related_entity_type: Optional[str] = None,
    ) -> Notification:
        notification = await self.notification_repo.create(
            title=title,
            message=message,
            type=type_,
            user_id=user_id,
            related_entity_id=related_entity_id,
            related_entity_type=related_entity_type,
        )

        # Publish to Redis so every FastAPI replica (and this one) fans the
        # event out to its locally connected WebSocket clients.
        from app.websocket.redis_broadcaster import publish_notification

        await publish_notification(
            {
                "event": "notification",
                "data": {
                    "id": str(notification.id),
                    "title": notification.title,
                    "message": notification.message,
                    "type": notification.type.value,
                },
            }
        )
        return notification
