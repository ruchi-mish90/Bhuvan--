import uuid
from datetime import date, timedelta
from typing import Optional

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.settings import settings
from app.core.logging import app_logger
from app.models.chat import MessageRole
from app.repositories.chat_repository import ChatRepository
from app.repositories.climate_repository import ClimateRepository
from app.repositories.district_repository import DistrictRepository
from app.repositories.forecast_repository import ForecastRepository

SYSTEM_PROMPT = (
    "You are the AI Assistant embedded in a climate & disaster intelligence "
    "platform for India. Answer concisely using the district data context "
    "provided. If context is insufficient, say so rather than guessing "
    "specific numbers. Keep answers under 150 words unless asked for detail."
)


class ChatService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.chat_repo = ChatRepository(session)
        self.district_repo = DistrictRepository(session)
        self.climate_repo = ClimateRepository(session)
        self.forecast_repo = ForecastRepository(session)

    async def _build_context(self, district_id: Optional[uuid.UUID]) -> str:
        if not district_id:
            return "No specific district selected."
        district = await self.district_repo.get(district_id)
        if not district:
            return "District not found."
        history = await self.climate_repo.get_history(
            district_id, date.today() - timedelta(days=7), date.today()
        )
        lines = [f"District: {district.name}, {district.state}"]
        for row in history[-7:]:
            lines.append(
                f"{row.record_date}: temp_avg={row.temperature_avg_c}C, "
                f"precip={row.precipitation_mm}mm, humidity={row.humidity_pct}%"
            )
        return "\n".join(lines)

    async def send_message(
        self,
        message: str,
        session_id: Optional[uuid.UUID],
        district_id: Optional[uuid.UUID],
        user_id: Optional[uuid.UUID],
    ) -> tuple[uuid.UUID, str]:
        session_id = session_id or uuid.uuid4()

        await self.chat_repo.create(
            session_id=session_id,
            user_id=user_id,
            role=MessageRole.USER,
            content=message,
            context_district_id=district_id,
        )

        context = await self._build_context(district_id)
        reply = await self._call_claude(message, context)

        await self.chat_repo.create(
            session_id=session_id,
            user_id=user_id,
            role=MessageRole.ASSISTANT,
            content=reply,
            context_district_id=district_id,
        )
        return session_id, reply

    async def _call_claude(self, message: str, context: str) -> str:
        if not settings.ANTHROPIC_API_KEY:
            app_logger.warning("ANTHROPIC_API_KEY not set; returning canned AI response.")
            return (
                "AI assistant is not configured yet (missing ANTHROPIC_API_KEY). "
                "Once configured, I'll answer using live district climate context."
            )

        payload = {
            "model": settings.AI_MODEL,
            "max_tokens": 500,
            "system": SYSTEM_PROMPT,
            "messages": [
                {
                    "role": "user",
                    "content": f"Context:\n{context}\n\nQuestion: {message}",
                }
            ],
        }
        headers = {
            "x-api-key": settings.ANTHROPIC_API_KEY,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    "https://api.anthropic.com/v1/messages", json=payload, headers=headers
                )
                response.raise_for_status()
                data = response.json()
                text_blocks = [b["text"] for b in data.get("content", []) if b.get("type") == "text"]
                return "\n".join(text_blocks) if text_blocks else "No response generated."
        except httpx.HTTPStatusError as exc:
            # Surface *why* it failed in the logs (bad model name, invalid key,
            # rate limit, etc.) but never let that become an unhandled 500 --
            # the chat UI should show a message, not a broken request.
            app_logger.error(
                f"Anthropic API returned {exc.response.status_code}: {exc.response.text[:300]}"
            )
            return (
                "I couldn't reach the AI model right now (the request to Anthropic's API failed). "
                "This is usually an invalid API key or model name on the backend -- check the "
                "server logs for the exact error, then verify ANTHROPIC_API_KEY and AI_MODEL in .env."
            )
        except httpx.HTTPError as exc:
            app_logger.error(f"Anthropic API request failed: {exc}")
            return "I couldn't reach the AI model right now (network error). Please try again shortly."

    async def get_history(self, session_id: uuid.UUID):
        return await self.chat_repo.get_session_messages(session_id)
