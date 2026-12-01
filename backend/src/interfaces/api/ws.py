from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from application.realtime.connection_manager import manager


router = APIRouter(tags=["realtime"])


@router.websocket("/api/ws")
async def dashboard_socket(websocket: WebSocket) -> None:
    """Dashboard live channel. Server → browser only; not a device channel."""
    await manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)