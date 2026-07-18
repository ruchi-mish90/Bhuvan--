from unittest.mock import AsyncMock, patch

import pytest


@pytest.mark.integration
async def test_chat_without_api_key_returns_canned_response(client, sample_district):
    """With no ANTHROPIC_API_KEY configured, ChatService should degrade gracefully."""
    response = await client.post(
        "/api/chat",
        json={"message": "What's the flood risk here?", "district_id": str(sample_district.id)},
    )
    assert response.status_code == 200
    body = response.json()
    assert "session_id" in body
    assert len(body["messages"]) == 2  # user + assistant


@pytest.mark.integration
async def test_chat_with_mocked_claude_reply(client, sample_district):
    with patch(
        "app.services.chat_service.ChatService._call_claude",
        new=AsyncMock(return_value="Flood risk is currently low based on recent rainfall."),
    ):
        response = await client.post(
            "/api/chat",
            json={"message": "What's the flood risk here?", "district_id": str(sample_district.id)},
        )
    assert response.status_code == 200
    body = response.json()
    assert body["reply"] == "Flood risk is currently low based on recent rainfall."


@pytest.mark.integration
async def test_chat_history_returns_session_messages(client, sample_district):
    send_response = await client.post(
        "/api/chat",
        json={"message": "Hello", "district_id": str(sample_district.id)},
    )
    session_id = send_response.json()["session_id"]

    history_response = await client.get("/api/chat/history", params={"session_id": session_id})
    assert history_response.status_code == 200
    assert len(history_response.json()) == 2
