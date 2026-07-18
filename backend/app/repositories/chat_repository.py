import uuid
from typing import Sequence

from sqlalchemy import select

from app.models.chat import ChatHistory
from app.repositories.base import BaseRepository


class ChatRepository(BaseRepository[ChatHistory]):
    model = ChatHistory

    async def get_session_messages(self, session_id: uuid.UUID) -> Sequence[ChatHistory]:
        result = await self.session.execute(
            select(ChatHistory)
            .where(ChatHistory.session_id == session_id)
            .order_by(ChatHistory.created_at)
        )
        return result.scalars().all()
