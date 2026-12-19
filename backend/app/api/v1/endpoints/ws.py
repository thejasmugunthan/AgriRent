from __future__ import annotations

from datetime import datetime, timezone
import threading
from typing import Any
import weakref

from fastapi import APIRouter, Depends, Query, WebSocket, WebSocketDisconnect
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import AppException
from app.core.security import decode_access_token
from app.core.ws_manager import ws_manager
from app.dependencies.db import get_db
from app.models.auth import User
from app.services.messaging_service import MessagingService

router = APIRouter(tags=["WebSocket"])

_SESSION_LOCKS: weakref.WeakKeyDictionary[Session, threading.Lock] = weakref.WeakKeyDictionary()
_LOCKS_GUARD = threading.Lock()


# Return a per-session lock so shared test sessions serialize DB access safely
def _get_session_lock(db: Session) -> threading.Lock:
    with _LOCKS_GUARD:
        lock = _SESSION_LOCKS.get(db)
        if lock is None:
            lock = threading.Lock()
            _SESSION_LOCKS[db] = lock
        return lock


# Authenticate WebSocket token and load active non-locked user from database
def _authenticate_ws_user(token: str | None, db: Session) -> User | None:
    if not token:
        return None
    try:
        payload = decode_access_token(token)
    except ValueError:
        return None

    token_type = payload.get("type")
    if token_type is not None and token_type != "access":
        return None

    sub = payload.get("sub")
    if sub is None:
        return None
    try:
        user_id = int(sub)
    except (TypeError, ValueError):
        return None

    with _get_session_lock(db):
        user = db.scalars(
            select(User).where(
                User.user_id == user_id,
                User.is_active == True,  # noqa: E712
            )
        ).first()
    if user is None:
        return None
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    if user.is_locked and (user.lockout_end is None or user.lockout_end > now):
        return None
    return user


# Parse a conversation ID value into a positive integer if valid
def _parse_conversation_id(raw_value: Any) -> int | None:
    if raw_value is None or isinstance(raw_value, bool):
        return None
    try:
        cid = int(raw_value)
    except (TypeError, ValueError):
        return None
    return cid if cid >= 1 else None


@router.websocket("/ws")
# Handle authenticated WebSocket connections, room joins, and real-time messages
async def websocket_endpoint(
    websocket: WebSocket,
    token: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> None:
    user = _authenticate_ws_user(token, db)
    if user is None:
        await websocket.close(code=4401, reason="Unauthorized")
        return

    await ws_manager.connect(websocket, user.user_id)
    try:
        while True:
            try:
                frame = await websocket.receive_json()
            except WebSocketDisconnect:
                break
            except Exception:
                await websocket.send_json(
                    {"type": "error", "code": 400, "message": "Invalid JSON frame."}
                )
                continue

            if not isinstance(frame, dict):
                await websocket.send_json(
                    {"type": "error", "code": 400, "message": "Frame must be a JSON object."}
                )
                continue

            frame_type = frame.get("type")
            if frame_type in ("join", "conversation:join"):
                cid = _parse_conversation_id(
                    frame.get("conversationId") or frame.get("conversation_id")
                )
                if cid is None:
                    await websocket.send_json(
                        {"type": "error", "code": 422, "message": "Valid conversationId is required."}
                    )
                    continue
                try:
                    with _get_session_lock(db):
                        MessagingService.require_active_participant(db, cid, user.user_id)
                except AppException as exc:
                    error_code = 4403 if exc.status_code == 403 else exc.status_code
                    await websocket.send_json(
                        {"type": "error", "code": error_code, "message": exc.message}
                    )
                    continue
                ws_manager.join_room(websocket, cid)
                continue

            if frame_type in ("leave", "conversation:leave"):
                cid = _parse_conversation_id(
                    frame.get("conversationId") or frame.get("conversation_id")
                )
                if cid is not None:
                    ws_manager.leave_room(websocket, cid)
                continue

            if frame_type in ("message", "message:send"):
                cid = _parse_conversation_id(
                    frame.get("conversationId") or frame.get("conversation_id")
                )
                raw_content = (
                    frame.get("content")
                    or frame.get("messageContent")
                    or frame.get("message_content")
                )
                content = raw_content.strip() if isinstance(raw_content, str) else ""
                if cid is None or not content or len(content) > 4000:
                    await websocket.send_json(
                        {
                            "type": "error",
                            "code": 422,
                            "message": "Valid conversationId and non-empty content (<= 4000 chars) are required.",
                        }
                    )
                    continue

                try:
                    with _get_session_lock(db):
                        message_item, _ = MessagingService.create_message(
                            db,
                            cid,
                            user,
                            content=content,
                            message_type="TEXT",
                        )
                except AppException as exc:
                    error_code = 4403 if exc.status_code == 403 else exc.status_code
                    await websocket.send_json(
                        {"type": "error", "code": error_code, "message": exc.message}
                    )
                    continue

                await ws_manager.broadcast_to_room(
                    cid,
                    {"type": "message", "data": message_item.model_dump(mode="json")},
                )
                continue

            if frame_type == "ping":
                await websocket.send_json({"type": "pong"})
                continue

            await websocket.send_json(
                {
                    "type": "error",
                    "code": 400,
                    "message": f"Unsupported WebSocket frame type '{frame_type}'.",
                }
            )
    finally:
        ws_manager.disconnect(websocket)
