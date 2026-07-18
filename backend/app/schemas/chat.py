import uuid
from typing import List, Optional

from pydantic import BaseModel

from app.models.chat import MessageRole
from app.schemas.common import ORMModel


class ChatRequest(BaseModel):
    session_id: Optional[uuid.UUID] = None
    message: str
    district_id: Optional[uuid.UUID] = None


class ChatMessageOut(ORMModel):
    id: uuid.UUID
    session_id: uuid.UUID
    role: MessageRole
    content: str


class ChatResponse(BaseModel):
    session_id: uuid.UUID
    reply: str
    messages: List[ChatMessageOut] = []
