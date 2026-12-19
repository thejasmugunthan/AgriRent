import type { ChatMessage, ConversationSummary } from "@/types/marketplace";
import { httpClient, unwrapEnvelope } from "@/services/httpClient";

type RawRecord = Record<string, unknown>;

// Normalize a backend conversation record into ConversationSummary.
function normalizeConversation(raw: RawRecord): ConversationSummary {
  const otherList = Array.isArray(raw.otherParticipants)
    ? (raw.otherParticipants as RawRecord[])
    : [];
  const other =
    (raw.otherParticipant as RawRecord | undefined) ?? otherList[0];
  const lastMsg = raw.lastMessage as RawRecord | undefined;

  return {
    conversationId: Number(raw.conversationId ?? raw.ConversationId ?? 0),
    conversationType: String(
      raw.conversationType ?? raw.ConversationType ?? "BOOKING"
    ),
    bookingId: (raw.bookingId ?? raw.BookingId ?? null) as number | null,
    subject: (raw.subject ?? raw.Subject ?? null) as string | null,
    otherParticipant: other
      ? {
          userId: Number(other.userId ?? other.UserId ?? 0),
          fullName: String(
            other.fullName ??
              ([other.firstName, other.lastName].filter(Boolean).join(" ") ||
                "Participant")
          ),
          role: other.role ? String(other.role) : undefined,
        }
      : null,
    lastMessageText: (raw.lastMessagePreview ??
      raw.lastMessageText ??
      lastMsg?.messageContent ??
      lastMsg?.content ??
      null) as string | null,
    lastMessageAt: (raw.lastMessageAt ??
      lastMsg?.sentAt ??
      raw.updatedAt ??
      null) as string | null,
    unreadCount: Number(raw.unreadCount ?? 0),
  };
}

// Normalize a backend message record into ChatMessage.
export function normalizeMessage(raw: RawRecord): ChatMessage {
  return {
    messageId: Number(raw.messageId ?? raw.MessageId ?? 0),
    conversationId: Number(raw.conversationId ?? raw.ConversationId ?? 0),
    senderId: Number(raw.senderId ?? raw.SenderId ?? 0),
    senderName: raw.senderName ? String(raw.senderName) : undefined,
    messageType: String(raw.messageType ?? raw.MessageType ?? "TEXT"),
    messageContent: String(
      raw.messageContent ?? raw.content ?? raw.MessageContent ?? raw.message ?? ""
    ),
    attachmentUrl: (raw.attachmentUrl ?? raw.AttachmentUrl ?? null) as
      | string
      | null,
    sentAt: String(raw.sentAt ?? raw.SentAt ?? new Date().toISOString()),
  };
}

// List all conversations for the signed-in user.
export async function fetchConversations(): Promise<ConversationSummary[]> {
  const res = await httpClient.get("/messaging/conversations");
  const data = unwrapEnvelope<{ items?: RawRecord[] } | RawRecord[]>(res.data);
  const list = Array.isArray(data) ? data : data?.items ?? [];
  return list.map(normalizeConversation);
}

// Create or fetch a conversation for a booking or participant.
export async function createOrGetConversation(payload: {
  bookingId?: number;
  participantUserId?: number;
  conversationType?: string;
  subject?: string;
}): Promise<ConversationSummary> {
  const res = await httpClient.post("/messaging/conversations", payload);
  return normalizeConversation(unwrapEnvelope<RawRecord>(res.data));
}

// Fetch messages in a conversation ordered chronologically.
export async function fetchConversationMessages(
  conversationId: number
): Promise<ChatMessage[]> {
  const res = await httpClient.get(
    `/messaging/conversations/${conversationId}/messages`
  );
  const data = unwrapEnvelope<{ items?: RawRecord[] } | RawRecord[]>(res.data);
  const list = Array.isArray(data) ? data : data?.items ?? [];
  return list.map(normalizeMessage);
}

// Send a new message in a conversation via REST fallback or primary submit.
export async function sendConversationMessage(
  conversationId: number,
  payload: { messageContent: string; messageType?: string; attachmentUrl?: string }
): Promise<ChatMessage> {
  const res = await httpClient.post(
    `/messaging/conversations/${conversationId}/messages`,
    payload
  );
  return normalizeMessage(unwrapEnvelope<RawRecord>(res.data));
}

// Mark all messages in a conversation as read by the current user.
export async function markConversationRead(
  conversationId: number
): Promise<void> {
  await httpClient.post(`/messaging/conversations/${conversationId}/read`);
}
