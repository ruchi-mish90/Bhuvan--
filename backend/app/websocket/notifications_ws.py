from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.core.logging import app_logger
from app.websocket.connection_manager import connection_manager

router = APIRouter()


@router.websocket("/ws/notifications")
async def notifications_ws(websocket: WebSocket) -> None:
    """
    Real-time channel for: alert broadcasts, live dashboard metric pushes,
    simulation progress updates. The frontend's NotificationPanel connects
    here on mount.

    Message shape sent to clients:
        {"event": "notification" | "alert" | "simulation_progress" | "dashboard_update",
         "data": {...}}
    """
    await connection_manager.connect(websocket)
    try:
        while True:
            # We don't require inbound messages, but reading keeps the
            # connection alive and lets clients send optional pings.
            data = await websocket.receive_text()
            if data == "ping":
                await connection_manager.send_personal_message({"event": "pong"}, websocket)
    except WebSocketDisconnect:
        connection_manager.disconnect(websocket)
    except Exception as exc:  # noqa: BLE001
        app_logger.error(f"WebSocket error: {exc}")
        connection_manager.disconnect(websocket)
