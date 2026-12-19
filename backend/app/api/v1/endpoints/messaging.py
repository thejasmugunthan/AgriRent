from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.core.ws_manager import ws_manager
from app.dependencies.auth import get_current_user
from app.dependencies.db import get_db
from app.models.auth import User
from app.schemas.messaging import CreateConversationRequest, SendMessageRequest
from app.services.messaging_service import MessagingService

router = APIRouter(prefix="/messaging", tags=["Messaging"])


@router.get("/conversations", summary="List active conversations for the current user")
# List active conversations where the current user is an active participant
def list_conversations(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    data = MessagingService.list_conversations(db, current_user.user_id)
    return {
        "success": True,
        "data": data.model_dump(mode="json"),
        "meta": {"requestId": getattr(request.state, "request_id", None)},
    }


@router.post("/conversations", summary="Create or fetch an existing booking or support conversation")
# Create or fetch a BOOKING, SUPPORT, or DIRECT conversation
def create_or_get_conversation(
    payload: CreateConversationRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    data = MessagingService.create_or_get_conversation(db, current_user, payload)
    return {
        "success": True,
        "data": data.model_dump(mode="json"),
        "meta": {"requestId": getattr(request.state, "request_id", None)},
    }


@router.get(
    "/conversations/{conversation_id}/messages",
    summary="List cursor-paginated messages for a conversation",
)
# Fetch cursor-paginated messages for a conversation participant
def list_conversation_messages(
    conversation_id: int,
    request: Request,
    cursor: int | None = Query(default=None, ge=1),
    limit: int = Query(default=30, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    data = MessagingService.list_messages(
        db,
        conversation_id,
        current_user.user_id,
        cursor=cursor,
        limit=limit,
    )
    return {
        "success": True,
        "data": data.model_dump(mode="json"),
        "meta": {"requestId": getattr(request.state, "request_id", None)},
    }


@router.post(
    "/conversations/{conversation_id}/messages",
    status_code=status.HTTP_201_CREATED,
    summary="Send a message in a conversation and broadcast via WebSocket",
)
# Persist a new conversation message and broadcast it to connected participants
async def send_conversation_message(
    conversation_id: int,
    payload: SendMessageRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    message_item, participant_ids = MessagingService.create_message(
        db,
        conversation_id,
        current_user,
        content=payload.content,
        message_type=payload.messageType,
        attachment_url=payload.attachmentUrl,
    )
    serialized = message_item.model_dump(mode="json")
    await ws_manager.broadcast_to_conversation(
        conversation_id,
        {"type": "message", "data": serialized},
        participant_user_ids=participant_ids,
    )
    return {
        "success": True,
        "data": serialized,
        "meta": {"requestId": getattr(request.state, "request_id", None)},
    }


@router.post(
    "/conversations/{conversation_id}/read",
    summary="Mark all messages in a conversation as read by the current user",
)
# Update the current participant's last_read_at timestamp to UTC now
def mark_conversation_read(
    conversation_id: int,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    data = MessagingService.mark_read(db, conversation_id, current_user.user_id)
    return {
        "success": True,
        "data": data.model_dump(mode="json"),
        "meta": {"requestId": getattr(request.state, "request_id", None)},
    }
