import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.core.security import CurrentUser, get_optional_user
from app.schemas.chat import ChatMessageOut, ChatRequest, ChatResponse
from app.services.chat_service import ChatService

router = APIRouter(prefix="/chat", tags=["AI Assistant"])


@router.post("", response_model=ChatResponse)
async def send_chat_message(
    payload: ChatRequest,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser | None = Depends(get_optional_user),
):
    service = ChatService(db)
    session_id, reply = await service.send_message(
        message=payload.message,
        session_id=payload.session_id,
        district_id=payload.district_id,
        user_id=uuid.UUID(user.id) if user else None,
    )
    messages = await service.get_history(session_id)
    return ChatResponse(
        session_id=session_id,
        reply=reply,
        messages=[ChatMessageOut.model_validate(m) for m in messages],
    )


@router.get("/history", response_model=list[ChatMessageOut])
async def get_chat_history(session_id: uuid.UUID = Query(...), db: AsyncSession = Depends(get_db)):
    service = ChatService(db)
    messages = await service.get_history(session_id)
    return [ChatMessageOut.model_validate(m) for m in messages]
