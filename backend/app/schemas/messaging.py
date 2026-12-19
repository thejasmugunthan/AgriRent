from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, model_validator


class CreateConversationRequest(BaseModel):
    """Request payload for creating or fetching a conversation."""

    model_config = ConfigDict(
        populate_by_name=True,
        str_strip_whitespace=True,
        extra="forbid",
    )

    conversationType: Literal["BOOKING", "SUPPORT", "DIRECT"] = Field(
        default="BOOKING",
        validation_alias=AliasChoices("conversationType", "conversation_type"),
    )
    bookingId: int | None = Field(
        default=None,
        ge=1,
        validation_alias=AliasChoices("bookingId", "booking_id"),
    )
    subject: str | None = Field(default=None, max_length=200)
    participantUserId: int | None = Field(
        default=None,
        ge=1,
        validation_alias=AliasChoices("participantUserId", "participant_user_id", "recipientId"),
    )

    @model_validator(mode="after")
    # Validate required fields based on conversation type
    def validate_conversation_target(self) -> CreateConversationRequest:
        if self.conversationType == "BOOKING" and self.bookingId is None:
            raise ValueError("bookingId is required for BOOKING conversations")
        if self.conversationType == "DIRECT" and self.participantUserId is None:
            raise ValueError("participantUserId is required for DIRECT conversations")
        return self


class SendMessageRequest(BaseModel):
    """Request payload for sending a message to a conversation."""

    model_config = ConfigDict(
        populate_by_name=True,
        str_strip_whitespace=True,
        extra="forbid",
    )

    content: str | None = Field(
        default=None,
        max_length=4000,
        validation_alias=AliasChoices("content", "messageContent", "message_content", "message"),
    )
    messageType: Literal["TEXT", "IMAGE", "DOCUMENT"] = Field(
        default="TEXT",
        validation_alias=AliasChoices("messageType", "message_type"),
    )
    attachmentUrl: str | None = Field(
        default=None,
        max_length=1000,
        validation_alias=AliasChoices("attachmentUrl", "attachment_url"),
    )

    @model_validator(mode="after")
    # Ensure TEXT messages carry non-empty content and attachments include a URL
    def validate_message_body(self) -> SendMessageRequest:
        if self.messageType == "TEXT":
            if not self.content or not self.content.strip():
                raise ValueError("content must not be empty for TEXT messages")
        elif not self.attachmentUrl and (not self.content or not self.content.strip()):
            raise ValueError("attachmentUrl or content is required for non-TEXT messages")
        return self


class ParticipantSummary(BaseModel):
    """Summary of an active conversation participant."""

    userId: int
    firstName: str
    lastName: str
    fullName: str
    lastReadAt: datetime | None = None


class MessageItem(BaseModel):
    """Serialized message item returned by REST and WebSocket endpoints."""

    messageId: int
    conversationId: int
    senderId: int
    senderName: str
    messageType: str
    messageContent: str | None = None
    content: str | None = None
    attachmentUrl: str | None = None
    sentAt: datetime
    editedAt: datetime | None = None


class ConversationSummary(BaseModel):
    """Serialized conversation summary with preview, participants, and unread count."""

    conversationId: int
    conversationType: str
    bookingId: int | None = None
    subject: str | None = None
    isActive: bool
    createdAt: datetime
    updatedAt: datetime | None = None
    lastMessage: MessageItem | None = None
    lastMessagePreview: str | None = None
    otherParticipants: list[ParticipantSummary] = []
    unreadCount: int = 0


class ConversationListData(BaseModel):
    """List container for active user conversations."""

    items: list[ConversationSummary]


class MessageListData(BaseModel):
    """Cursor-paginated list container for conversation messages."""

    items: list[MessageItem]
    nextCursor: int | None = None
    hasMore: bool = False
    limit: int = 30


class MarkReadData(BaseModel):
    """Result payload after marking a conversation as read."""

    conversationId: int
    lastReadAt: datetime
