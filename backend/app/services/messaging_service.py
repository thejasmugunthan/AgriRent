from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import AppException
from app.models.auth import User
from app.models.booking import Booking
from app.models.communication import Conversation, ConversationParticipant, Message
from app.schemas.messaging import (
    ConversationListData,
    ConversationSummary,
    CreateConversationRequest,
    MarkReadData,
    MessageItem,
    MessageListData,
    ParticipantSummary,
)


# Return current naive UTC datetime truncated to whole seconds for DATETIME2(0)
def _utc_now_sec() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)


# Format a user's full display name safely
def _format_user_name(user: User | None) -> str:
    if user is None:
        return "User"
    full_name = f"{user.first_name} {user.last_name}".strip()
    return full_name or "User"


# Convert a Message ORM instance into a MessageItem DTO
def _to_message_item(msg: Message) -> MessageItem:
    return MessageItem(
        messageId=msg.message_id,
        conversationId=msg.conversation_id,
        senderId=msg.sender_id,
        senderName=_format_user_name(msg.sender),
        messageType=msg.message_type,
        messageContent=msg.message_content,
        content=msg.message_content,
        attachmentUrl=msg.attachment_url,
        sentAt=msg.sent_at,
        editedAt=msg.edited_at,
    )


# Derive a concise preview string from the latest message
def _preview_text(msg: Message | None) -> str | None:
    if msg is None:
        return None
    if msg.message_content:
        text = msg.message_content.strip()
        return text[:120] if len(text) > 120 else text
    if msg.attachment_url:
        return "[Attachment]"
    return None


class MessagingService:
    """Business logic for conversations, participant authorization, and messages."""

    @staticmethod
    # Fetch an active conversation and verify active participant membership
    def require_active_participant(
        db: Session,
        conversation_id: int,
        user_id: int,
    ) -> tuple[Conversation, ConversationParticipant]:
        conversation = db.scalars(
            select(Conversation).where(
                Conversation.conversation_id == conversation_id,
                Conversation.is_active == True,  # noqa: E712
            )
        ).first()
        if conversation is None:
            raise AppException(
                code="CONVERSATION_NOT_FOUND",
                message=f"Conversation {conversation_id} was not found.",
                status_code=404,
            )

        participant = db.scalars(
            select(ConversationParticipant).where(
                ConversationParticipant.conversation_id == conversation_id,
                ConversationParticipant.user_id == user_id,
                ConversationParticipant.is_active == True,  # noqa: E712
                ConversationParticipant.left_at.is_(None),
            )
        ).first()
        if participant is None:
            raise AppException(
                code="FORBIDDEN",
                message="You are not an active participant in this conversation.",
                status_code=403,
            )
        return conversation, participant

    @staticmethod
    # Ensure a user is an active participant in a conversation without violating uniqueness
    def _ensure_participant(db: Session, conversation_id: int, user_id: int) -> None:
        existing = db.scalars(
            select(ConversationParticipant).where(
                ConversationParticipant.conversation_id == conversation_id,
                ConversationParticipant.user_id == user_id,
            )
        ).first()
        if existing is None:
            db.add(
                ConversationParticipant(
                    conversation_id=conversation_id,
                    user_id=user_id,
                    joined_at=_utc_now_sec(),
                    is_active=True,
                )
            )
        elif not existing.is_active or existing.left_at is not None:
            existing.is_active = True
            existing.left_at = None

    @staticmethod
    # Build a ConversationSummary DTO for a conversation and viewer
    def _build_conversation_summary(
        db: Session,
        conversation: Conversation,
        viewer_id: int,
        viewer_last_read_at: datetime | None,
    ) -> ConversationSummary:
        participants = list(
            db.scalars(
                select(ConversationParticipant)
                .options(joinedload(ConversationParticipant.user))
                .where(
                    ConversationParticipant.conversation_id == conversation.conversation_id,
                    ConversationParticipant.is_active == True,  # noqa: E712
                    ConversationParticipant.left_at.is_(None),
                )
                .order_by(ConversationParticipant.conversation_participant_id.asc())
            ).all()
        )
        other_participants = [
            ParticipantSummary(
                userId=p.user_id,
                firstName=p.user.first_name if p.user else "",
                lastName=p.user.last_name if p.user else "",
                fullName=_format_user_name(p.user),
                lastReadAt=p.last_read_at,
            )
            for p in participants
            if p.user_id != viewer_id
        ]

        last_msg = db.scalars(
            select(Message)
            .options(joinedload(Message.sender))
            .where(
                Message.conversation_id == conversation.conversation_id,
                Message.deleted_at.is_(None),
            )
            .order_by(Message.message_id.desc())
            .limit(1)
        ).first()

        unread_stmt = select(func.count(Message.message_id)).where(
            Message.conversation_id == conversation.conversation_id,
            Message.deleted_at.is_(None),
            Message.sender_id != viewer_id,
        )
        if viewer_last_read_at is not None:
            unread_stmt = unread_stmt.where(Message.sent_at > viewer_last_read_at)
        unread_count = int(db.scalar(unread_stmt) or 0)

        return ConversationSummary(
            conversationId=conversation.conversation_id,
            conversationType=conversation.conversation_type,
            bookingId=conversation.booking_id,
            subject=conversation.subject,
            isActive=bool(conversation.is_active),
            createdAt=conversation.created_at,
            updatedAt=conversation.updated_at,
            lastMessage=_to_message_item(last_msg) if last_msg else None,
            lastMessagePreview=_preview_text(last_msg),
            otherParticipants=other_participants,
            unreadCount=unread_count,
        )

    @staticmethod
    # List active conversations where the current user is an active participant
    def list_conversations(db: Session, user_id: int) -> ConversationListData:
        rows = db.execute(
            select(Conversation, ConversationParticipant.last_read_at)
            .join(
                ConversationParticipant,
                ConversationParticipant.conversation_id == Conversation.conversation_id,
            )
            .where(
                Conversation.is_active == True,  # noqa: E712
                ConversationParticipant.user_id == user_id,
                ConversationParticipant.is_active == True,  # noqa: E712
                ConversationParticipant.left_at.is_(None),
            )
            .order_by(
                func.coalesce(Conversation.updated_at, Conversation.created_at).desc(),
                Conversation.conversation_id.desc(),
            )
        ).all()

        items = [
            MessagingService._build_conversation_summary(db, conv, user_id, last_read_at)
            for conv, last_read_at in rows
        ]
        return ConversationListData(items=items)

    @staticmethod
    # Create or fetch an existing BOOKING, SUPPORT, or DIRECT conversation
    def create_or_get_conversation(
        db: Session,
        current_user: User,
        payload: CreateConversationRequest,
    ) -> ConversationSummary:
        if payload.conversationType == "BOOKING":
            booking = db.scalars(
                select(Booking)
                .options(joinedload(Booking.equipment))
                .where(Booking.booking_id == payload.bookingId)
            ).first()
            if booking is None or booking.equipment is None:
                raise AppException(
                    code="BOOKING_NOT_FOUND",
                    message=f"Booking {payload.bookingId} was not found.",
                    status_code=404,
                )

            owner_id = booking.equipment.owner_id
            if current_user.user_id not in (booking.renter_id, owner_id):
                raise AppException(
                    code="FORBIDDEN",
                    message="Only the renter or equipment owner may access this booking conversation.",
                    status_code=403,
                )

            existing = db.scalars(
                select(Conversation)
                .where(
                    Conversation.conversation_type == "BOOKING",
                    Conversation.booking_id == booking.booking_id,
                    Conversation.is_active == True,  # noqa: E712
                )
                .order_by(Conversation.conversation_id.asc())
            ).first()
            if existing is not None:
                MessagingService._ensure_participant(db, existing.conversation_id, booking.renter_id)
                MessagingService._ensure_participant(db, existing.conversation_id, owner_id)
                db.commit()
                viewer_part = db.scalars(
                    select(ConversationParticipant).where(
                        ConversationParticipant.conversation_id == existing.conversation_id,
                        ConversationParticipant.user_id == current_user.user_id,
                    )
                ).first()
                return MessagingService._build_conversation_summary(
                    db,
                    existing,
                    current_user.user_id,
                    viewer_part.last_read_at if viewer_part else None,
                )

            now = _utc_now_sec()
            conv = Conversation(
                conversation_type="BOOKING",
                booking_id=booking.booking_id,
                subject=payload.subject or f"Booking {booking.booking_number}",
                created_at=now,
                updated_at=now,
                is_active=True,
            )
            db.add(conv)
            db.flush()
            for uid in dict.fromkeys([booking.renter_id, owner_id]):
                MessagingService._ensure_participant(db, conv.conversation_id, uid)
            db.commit()
            db.refresh(conv)
            return MessagingService._build_conversation_summary(db, conv, current_user.user_id, None)

        if payload.conversationType == "SUPPORT":
            if payload.bookingId is not None:
                booking = db.scalars(
                    select(Booking)
                    .options(joinedload(Booking.equipment))
                    .where(Booking.booking_id == payload.bookingId)
                ).first()
                if booking is None or booking.equipment is None:
                    raise AppException(
                        code="BOOKING_NOT_FOUND",
                        message=f"Booking {payload.bookingId} was not found.",
                        status_code=404,
                    )
                if current_user.user_id not in (booking.renter_id, booking.equipment.owner_id):
                    raise AppException(
                        code="FORBIDDEN",
                        message="You do not have access to this booking.",
                        status_code=403,
                    )

            existing_stmt = (
                select(Conversation, ConversationParticipant.last_read_at)
                .join(
                    ConversationParticipant,
                    ConversationParticipant.conversation_id == Conversation.conversation_id,
                )
                .where(
                    Conversation.conversation_type == "SUPPORT",
                    Conversation.is_active == True,  # noqa: E712
                    ConversationParticipant.user_id == current_user.user_id,
                    ConversationParticipant.is_active == True,  # noqa: E712
                    ConversationParticipant.left_at.is_(None),
                )
            )
            if payload.bookingId is not None:
                existing_stmt = existing_stmt.where(Conversation.booking_id == payload.bookingId)
            else:
                existing_stmt = existing_stmt.where(Conversation.booking_id.is_(None))

            existing_row = db.execute(
                existing_stmt.order_by(Conversation.conversation_id.desc())
            ).first()
            if existing_row is not None:
                existing_conv, last_read_at = existing_row
                return MessagingService._build_conversation_summary(
                    db, existing_conv, current_user.user_id, last_read_at
                )

            now = _utc_now_sec()
            conv = Conversation(
                conversation_type="SUPPORT",
                booking_id=payload.bookingId,
                subject=payload.subject or "AgriRent Support",
                created_at=now,
                updated_at=now,
                is_active=True,
            )
            db.add(conv)
            db.flush()
            MessagingService._ensure_participant(db, conv.conversation_id, current_user.user_id)
            db.commit()
            db.refresh(conv)
            return MessagingService._build_conversation_summary(db, conv, current_user.user_id, None)

        # DIRECT conversation
        target_user = db.scalars(
            select(User).where(
                User.user_id == payload.participantUserId,
                User.is_active == True,  # noqa: E712
            )
        ).first()
        if target_user is None:
            raise AppException(
                code="USER_NOT_FOUND",
                message=f"User {payload.participantUserId} was not found.",
                status_code=404,
            )

        candidate_rows = db.execute(
            select(Conversation, ConversationParticipant.last_read_at)
            .join(
                ConversationParticipant,
                ConversationParticipant.conversation_id == Conversation.conversation_id,
            )
            .where(
                Conversation.conversation_type == "DIRECT",
                Conversation.is_active == True,  # noqa: E712
                ConversationParticipant.user_id == current_user.user_id,
                ConversationParticipant.is_active == True,  # noqa: E712
                ConversationParticipant.left_at.is_(None),
            )
        ).all()
        for candidate, last_read_at in candidate_rows:
            other = db.scalars(
                select(ConversationParticipant).where(
                    ConversationParticipant.conversation_id == candidate.conversation_id,
                    ConversationParticipant.user_id == target_user.user_id,
                    ConversationParticipant.is_active == True,  # noqa: E712
                    ConversationParticipant.left_at.is_(None),
                )
            ).first()
            if other is not None:
                return MessagingService._build_conversation_summary(
                    db, candidate, current_user.user_id, last_read_at
                )

        now = _utc_now_sec()
        conv = Conversation(
            conversation_type="DIRECT",
            booking_id=None,
            subject=payload.subject,
            created_at=now,
            updated_at=now,
            is_active=True,
        )
        db.add(conv)
        db.flush()
        for uid in dict.fromkeys([current_user.user_id, target_user.user_id]):
            MessagingService._ensure_participant(db, conv.conversation_id, uid)
        db.commit()
        db.refresh(conv)
        return MessagingService._build_conversation_summary(db, conv, current_user.user_id, None)

    @staticmethod
    # Fetch cursor-paginated messages for a verified conversation participant
    def list_messages(
        db: Session,
        conversation_id: int,
        user_id: int,
        *,
        cursor: int | None = None,
        limit: int = 30,
    ) -> MessageListData:
        MessagingService.require_active_participant(db, conversation_id, user_id)

        stmt = (
            select(Message)
            .options(joinedload(Message.sender))
            .where(
                Message.conversation_id == conversation_id,
                Message.deleted_at.is_(None),
            )
        )
        if cursor is not None:
            stmt = stmt.where(Message.message_id < cursor)

        rows = list(
            db.scalars(stmt.order_by(Message.message_id.desc()).limit(limit + 1)).all()
        )
        has_more = len(rows) > limit
        page_rows = rows[:limit]
        next_cursor = page_rows[-1].message_id if has_more and page_rows else None
        page_rows.reverse()
        items = [_to_message_item(msg) for msg in page_rows]
        return MessageListData(
            items=items,
            nextCursor=next_cursor,
            hasMore=has_more,
            limit=limit,
        )

    @staticmethod
    # Persist a new message in a conversation and return its DTO with active participant IDs
    def create_message(
        db: Session,
        conversation_id: int,
        sender: User,
        *,
        content: str | None,
        message_type: str = "TEXT",
        attachment_url: str | None = None,
    ) -> tuple[MessageItem, list[int]]:
        conversation, _ = MessagingService.require_active_participant(
            db, conversation_id, sender.user_id
        )
        now = _utc_now_sec()
        msg = Message(
            conversation_id=conversation_id,
            sender_id=sender.user_id,
            message_type=message_type,
            message_content=content,
            attachment_url=attachment_url,
            sent_at=now,
        )
        db.add(msg)
        conversation.updated_at = now
        db.commit()
        db.refresh(msg)
        msg.sender = sender

        participant_ids = list(
            db.scalars(
                select(ConversationParticipant.user_id).where(
                    ConversationParticipant.conversation_id == conversation_id,
                    ConversationParticipant.is_active == True,  # noqa: E712
                    ConversationParticipant.left_at.is_(None),
                )
            ).all()
        )
        return _to_message_item(msg), participant_ids

    @staticmethod
    # Update the active participant's last_read_at timestamp to UTC now
    def mark_read(db: Session, conversation_id: int, user_id: int) -> MarkReadData:
        _, participant = MessagingService.require_active_participant(
            db, conversation_id, user_id
        )
        latest_sent_at = db.scalar(
            select(func.max(Message.sent_at)).where(
                Message.conversation_id == conversation_id,
                Message.deleted_at.is_(None),
            )
        )
        now = _utc_now_sec()
        read_at = max(now, latest_sent_at) if latest_sent_at is not None else now
        participant.last_read_at = read_at
        db.commit()
        return MarkReadData(conversationId=conversation_id, lastReadAt=read_at)
