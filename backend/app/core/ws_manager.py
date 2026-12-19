from __future__ import annotations

import logging
from typing import Any

from fastapi import WebSocket

logger = logging.getLogger("agrirent.ws")


class ConnectionManager:
    """In-memory WebSocket connection and conversation room manager."""

    # Initialize room and user connection registries
    def __init__(self) -> None:
        self.rooms: dict[int, set[WebSocket]] = {}
        self.user_connections: dict[int, set[WebSocket]] = {}
        self.socket_user: dict[WebSocket, int] = {}
        self.socket_rooms: dict[WebSocket, set[int]] = {}

    # Accept a WebSocket connection and register it under the user ID
    async def connect(self, websocket: WebSocket, user_id: int) -> None:
        await websocket.accept()
        self.socket_user[websocket] = user_id
        self.socket_rooms[websocket] = set()
        self.user_connections.setdefault(user_id, set()).add(websocket)

    # Remove a WebSocket connection from all rooms and user registries
    def disconnect(self, websocket: WebSocket) -> None:
        user_id = self.socket_user.pop(websocket, None)
        if user_id is not None:
            sockets = self.user_connections.get(user_id)
            if sockets is not None:
                sockets.discard(websocket)
                if not sockets:
                    self.user_connections.pop(user_id, None)

        joined_rooms = self.socket_rooms.pop(websocket, set())
        for conversation_id in joined_rooms:
            room = self.rooms.get(conversation_id)
            if room is not None:
                room.discard(websocket)
                if not room:
                    self.rooms.pop(conversation_id, None)

    # Subscribe a connected WebSocket to a conversation room
    def join_room(self, websocket: WebSocket, conversation_id: int) -> None:
        self.rooms.setdefault(conversation_id, set()).add(websocket)
        self.socket_rooms.setdefault(websocket, set()).add(conversation_id)

    # Unsubscribe a connected WebSocket from a conversation room
    def leave_room(self, websocket: WebSocket, conversation_id: int) -> None:
        room = self.rooms.get(conversation_id)
        if room is not None:
            room.discard(websocket)
            if not room:
                self.rooms.pop(conversation_id, None)
        socket_room_set = self.socket_rooms.get(websocket)
        if socket_room_set is not None:
            socket_room_set.discard(conversation_id)

    # Send a JSON payload to all WebSockets joined to a conversation room
    async def broadcast_to_room(self, conversation_id: int, payload: dict[str, Any]) -> None:
        targets = list(self.rooms.get(conversation_id, ()))
        await self._send_to_sockets(targets, payload)

    # Send a JSON payload to room members and any connected participant sockets
    async def broadcast_to_conversation(
        self,
        conversation_id: int,
        payload: dict[str, Any],
        participant_user_ids: list[int] | None = None,
    ) -> None:
        target_set: set[WebSocket] = set(self.rooms.get(conversation_id, ()))
        if participant_user_ids:
            for user_id in participant_user_ids:
                target_set.update(self.user_connections.get(user_id, ()))
        await self._send_to_sockets(list(target_set), payload)

    # Deliver JSON payload to sockets and prune broken connections safely
    async def _send_to_sockets(self, sockets: list[WebSocket], payload: dict[str, Any]) -> None:
        for websocket in sockets:
            try:
                await websocket.send_json(payload)
            except Exception as exc:
                logger.debug("Removing disconnected WebSocket during broadcast: %s", exc)
                self.disconnect(websocket)


ws_manager = ConnectionManager()
