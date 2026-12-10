import asyncio
import json
from datetime import datetime, timezone
from typing import Any, Dict, List

from fastapi import WebSocket


class ConnectionManager:
    """Manages active WebSocket clients and broadcasts real-time operational updates."""

    def __init__(self) -> None:
        self.active_connections: List[WebSocket] = []
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self.active_connections.append(websocket)

    async def disconnect(self, websocket: WebSocket) -> None:
        async with self._lock:
            if websocket in self.active_connections:
                self.active_connections.remove(websocket)

    async def broadcast(self, event_type: str, payload: Dict[str, Any]) -> None:
        message = json.dumps(
            {
                "event": event_type,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "data": payload,
            },
            default=str,
        )
        async with self._lock:
            connections = list(self.active_connections)

        stale: List[WebSocket] = []
        for connection in connections:
            try:
                await connection.send_text(message)
            except Exception:
                stale.append(connection)

        if stale:
            async with self._lock:
                for conn in stale:
                    if conn in self.active_connections:
                        self.active_connections.remove(conn)


ws_manager = ConnectionManager()
