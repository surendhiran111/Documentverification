"""WebSocket connection manager for live 10-step verification progress updates."""

import asyncio
from collections import defaultdict
from typing import Any, Dict, Set
from fastapi import WebSocket


class VerificationWSManager:
    """Manages active WebSocket subscribers per verification_request_id and global listeners."""

    def __init__(self) -> None:
        self.room_connections: Dict[str, Set[WebSocket]] = defaultdict(set)
        self.global_connections: Set[WebSocket] = set()

    async def connect(self, websocket: WebSocket, verification_id: str | None = None) -> None:
        await websocket.accept()
        if verification_id:
            self.room_connections[verification_id].add(websocket)
        else:
            self.global_connections.add(websocket)

    def disconnect(self, websocket: WebSocket, verification_id: str | None = None) -> None:
        if verification_id and verification_id in self.room_connections:
            self.room_connections[verification_id].discard(websocket)
        self.global_connections.discard(websocket)

    async def broadcast(self, verification_id: str, payload: Dict[str, Any]) -> None:
        targets = list(self.room_connections.get(verification_id, set())) + list(self.global_connections)
        dead: list[WebSocket] = []
        for ws in targets:
            try:
                await ws.send_json(payload)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.room_connections.get(verification_id, set()).discard(ws)
            self.global_connections.discard(ws)

    def broadcast_sync(self, verification_id: str, payload: Dict[str, Any]) -> None:
        """Best-effort broadcast from synchronous background threads."""
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(self.broadcast(verification_id, payload))
        except RuntimeError:
            pass


ws_manager = VerificationWSManager()
