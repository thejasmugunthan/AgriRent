import React, { useCallback, useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import {
  MessageSquare,
  Paperclip,
  Send,
  User,
  Wifi,
  WifiOff,
} from "lucide-react";
import { PortalShell } from "@/components/PortalNavbar";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { useAuth } from "@/hooks/useAuth";
import { useWebSocket, type WebSocketEvent } from "@/hooks/useWebSocket";
import { uploadFile } from "@/services/authApi";
import { extractApiError } from "@/services/httpClient";
import {
  createOrGetConversation,
  fetchConversationMessages,
  fetchConversations,
  markConversationRead,
  normalizeMessage,
  sendConversationMessage,
} from "@/services/messagingApi";
import type { ChatMessage, ConversationSummary } from "@/types/marketplace";

// Render the real-time booking messaging inbox backed by FastAPI REST and native WebSockets.
export default function ChatSupport() {
  const [searchParams] = useSearchParams();
  const { user, accessToken } = useAuth();
  const messagesEndRef = useRef<HTMLDivElement | null>(null);

  const bookingIdParam = searchParams.get("bookingId") || searchParams.get("rentalId");
  const otherIdParam = searchParams.get("otherId");

  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [activeConvId, setActiveConvId] = useState<number | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [draft, setDraft] = useState("");
  const [loadingConvs, setLoadingConvs] = useState(true);
  const [sending, setSending] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const activeConversation =
    conversations.find((c) => c.conversationId === activeConvId) ?? null;

  // Load conversations and open any booking conversation passed in the URL.
  const initConversations = useCallback(async () => {
    setLoadingConvs(true);
    setError(null);
    try {
      let list = await fetchConversations();
      if (bookingIdParam) {
        const numericBookingId = Number(bookingIdParam);
        const existing = list.find((c) => c.bookingId === numericBookingId);
        if (existing) {
          setActiveConvId(existing.conversationId);
        } else if (!Number.isNaN(numericBookingId)) {
          const created = await createOrGetConversation({
            bookingId: numericBookingId,
            participantUserId: otherIdParam ? Number(otherIdParam) : undefined,
            conversationType: "BOOKING",
          });
          list = [created, ...list];
          setActiveConvId(created.conversationId);
        }
      } else if (list.length > 0) {
        setActiveConvId((prev) => prev ?? list[0].conversationId);
      }
      setConversations(list);
    } catch (err) {
      setError(extractApiError(err, "Unable to load conversations."));
    } finally {
      setLoadingConvs(false);
    }
  }, [bookingIdParam, otherIdParam]);

  useEffect(() => {
    initConversations();
  }, [initConversations]);

  // Load messages and mark the active conversation as read.
  const loadThread = useCallback(async (conversationId: number) => {
    try {
      const thread = await fetchConversationMessages(conversationId);
      setMessages(thread);
      await markConversationRead(conversationId).catch(() => undefined);
      setConversations((prev) =>
        prev.map((c) =>
          c.conversationId === conversationId ? { ...c, unreadCount: 0 } : c
        )
      );
    } catch (err) {
      setError(extractApiError(err, "Unable to load messages."));
    }
  }, []);

  useEffect(() => {
    if (activeConvId) {
      loadThread(activeConvId);
    }
  }, [activeConvId, loadThread]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  // Handle incoming real-time WebSocket message frames.
  const handleWsEvent = useCallback(
    (evt: WebSocketEvent) => {
      const rawMsg =
        evt.message ??
        (evt.data && typeof evt.data === "object" ? evt.data : null);
      if (!rawMsg) return;
      const incoming = normalizeMessage(rawMsg);
      if (!incoming.messageContent && !incoming.attachmentUrl) return;

      if (incoming.conversationId === activeConvId) {
        setMessages((prev) => {
          if (
            incoming.messageId &&
            prev.some((m) => m.messageId === incoming.messageId)
          ) {
            return prev;
          }
          return [...prev, incoming];
        });
        markConversationRead(incoming.conversationId).catch(() => undefined);
      }

      setConversations((prev) =>
        prev.map((c) =>
          c.conversationId === incoming.conversationId
            ? {
                ...c,
                lastMessageText: incoming.messageContent,
                lastMessageAt: incoming.sentAt,
                unreadCount:
                  incoming.conversationId === activeConvId
                    ? 0
                    : c.unreadCount + 1,
              }
            : c
        )
      );
    },
    [activeConvId]
  );

  const { status: wsStatus, sendJson } = useWebSocket({
    token: accessToken,
    enabled: Boolean(user),
    onMessage: handleWsEvent,
  });

  useEffect(() => {
    if (wsStatus === "open" && activeConvId) {
      sendJson({ type: "join", conversationId: activeConvId });
    }
  }, [wsStatus, activeConvId, sendJson]);

  // Send a text message to the active conversation.
  const handleSend = async (e?: React.FormEvent) => {
    e?.preventDefault();
    if (!activeConvId || !draft.trim() || sending) return;

    setSending(true);
    setError(null);
    try {
      const sent = await sendConversationMessage(activeConvId, {
        messageContent: draft.trim(),
        messageType: "TEXT",
      });
      setMessages((prev) => {
        if (sent.messageId && prev.some((m) => m.messageId === sent.messageId)) {
          return prev;
        }
        return [...prev, sent];
      });
      setDraft("");
    } catch (err) {
      setError(extractApiError(err, "Failed to send message."));
    } finally {
      setSending(false);
    }
  };

  // Upload and send a file attachment message in the active conversation.
  const handleAttachment = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file || !activeConvId) return;
    setUploading(true);
    setError(null);
    try {
      const uploaded = await uploadFile(file);
      const sent = await sendConversationMessage(activeConvId, {
        messageContent: file.name,
        messageType: "IMAGE",
        attachmentUrl: uploaded.url,
      });
      setMessages((prev) => [...prev, sent]);
    } catch (err) {
      setError(extractApiError(err, "Unable to upload attachment."));
    } finally {
      setUploading(false);
      e.target.value = "";
    }
  };

  return (
    <PortalShell>
      <div className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="font-display text-2xl font-extrabold text-agri-ink">
              Messages
            </h1>
            <p className="text-sm text-agri-muted">
              Coordinate pickups, field delivery, and rental schedules directly
            </p>
          </div>
          <Badge variant={wsStatus === "open" ? "available" : "neutral"}>
            {wsStatus === "open" ? (
              <span className="inline-flex items-center gap-1.5">
                <Wifi className="h-3 w-3" /> Live Connected
              </span>
            ) : (
              <span className="inline-flex items-center gap-1.5">
                <WifiOff className="h-3 w-3" /> {wsStatus}
              </span>
            )}
          </Badge>
        </div>

        {error ? (
          <div
            role="alert"
            className="rounded-md border border-[#a8322d]/30 bg-red-50 px-4 py-3 text-sm text-[#a8322d]"
          >
            {error}
          </div>
        ) : null}

        <div className="grid min-h-[560px] overflow-hidden rounded-xl border border-agri-border-strong bg-white shadow-card lg:grid-cols-12">
          {/* Conversation List */}
          <aside className="border-b border-agri-border bg-agri-ivory/60 lg:col-span-4 lg:border-b-0 lg:border-r">
            <div className="border-b border-agri-border px-4 py-3 text-xs font-semibold uppercase tracking-wider text-agri-secondary">
              Conversations ({conversations.length})
            </div>

            {loadingConvs ? (
              <p className="p-4 text-xs text-agri-muted">
                Loading conversations...
              </p>
            ) : conversations.length === 0 ? (
              <div className="p-6 text-center text-xs text-agri-muted">
                No active booking conversations yet. Open chat from a booking in
                My Rentals or Owner Dashboard.
              </div>
            ) : (
              <div className="divide-y divide-agri-border">
                {conversations.map((conv) => {
                  const selected = conv.conversationId === activeConvId;
                  return (
                    <button
                      key={conv.conversationId}
                      type="button"
                      onClick={() => setActiveConvId(conv.conversationId)}
                      className={`flex w-full items-start gap-3 px-4 py-3.5 text-left transition-colors ${
                        selected ? "bg-white" : "hover:bg-white/70"
                      }`}
                    >
                      <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-agri-forest text-white">
                        <User className="h-4 w-4" />
                      </div>
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center justify-between gap-2">
                          <p className="truncate text-sm font-bold text-agri-ink">
                            {conv.otherParticipant?.fullName ||
                              conv.subject ||
                              `Booking #${conv.bookingId ?? conv.conversationId}`}
                          </p>
                          {conv.unreadCount > 0 ? (
                            <span className="rounded-full bg-agri-forest px-2 py-0.5 text-[10px] font-bold text-white">
                              {conv.unreadCount}
                            </span>
                          ) : null}
                        </div>
                        <p className="mt-0.5 truncate text-xs text-agri-muted">
                          {conv.lastMessageText || "Open conversation"}
                        </p>
                      </div>
                    </button>
                  );
                })}
              </div>
            )}
          </aside>

          {/* Active Thread */}
          <section className="flex flex-col lg:col-span-8">
            {!activeConversation ? (
              <div className="flex flex-1 flex-col items-center justify-center p-8 text-center text-agri-muted">
                <MessageSquare className="h-10 w-10 opacity-40" />
                <p className="mt-3 text-sm">
                  Select a conversation to view and send messages.
                </p>
              </div>
            ) : (
              <>
                <div className="flex items-center justify-between border-b border-agri-border px-5 py-3.5">
                  <div>
                    <h2 className="font-display text-base font-bold text-agri-ink">
                      {activeConversation.otherParticipant?.fullName ||
                        activeConversation.subject ||
                        `Conversation #${activeConversation.conversationId}`}
                    </h2>
                    {activeConversation.bookingId ? (
                      <p className="text-xs text-agri-muted">
                        Booking #{activeConversation.bookingId}
                      </p>
                    ) : null}
                  </div>
                </div>

                <div className="flex-1 space-y-3 overflow-y-auto p-5">
                  {messages.length === 0 ? (
                    <p className="py-12 text-center text-sm text-agri-muted">
                      No messages yet. Say hello to coordinate pickup or
                      delivery details.
                    </p>
                  ) : (
                    messages.map((m, idx) => {
                      const isSelf =
                        user?.userId !== undefined && m.senderId === user.userId;
                      return (
                        <div
                          key={m.messageId || idx}
                          className={`flex ${isSelf ? "justify-end" : "justify-start"}`}
                        >
                          <div
                            className={`max-w-[78%] rounded-xl px-4 py-2.5 text-sm shadow-subtle ${
                              isSelf
                                ? "bg-agri-forest text-white"
                                : "border border-agri-border bg-agri-ivory text-agri-ink"
                            }`}
                          >
                            {m.attachmentUrl ? (
                              <a
                                href={m.attachmentUrl}
                                target="_blank"
                                rel="noreferrer"
                                className="mb-1 block text-xs underline"
                              >
                                View attachment
                              </a>
                            ) : null}
                            <p className="whitespace-pre-wrap break-words">
                              {m.messageContent}
                            </p>
                            <p
                              className={`mt-1 text-[10px] ${
                                isSelf ? "text-white/70" : "text-agri-muted"
                              }`}
                            >
                              {new Date(m.sentAt).toLocaleTimeString([], {
                                hour: "2-digit",
                                minute: "2-digit",
                              })}
                            </p>
                          </div>
                        </div>
                      );
                    })
                  )}
                  <div ref={messagesEndRef} />
                </div>

                <form
                  onSubmit={handleSend}
                  className="flex items-center gap-2 border-t border-agri-border p-3.5"
                >
                  <label
                    title="Attach image or document"
                    className="inline-flex h-10 w-10 cursor-pointer items-center justify-center rounded-md border border-agri-border bg-agri-ivory text-agri-ink hover:bg-agri-ivory-muted"
                  >
                    <Paperclip className="h-4 w-4" />
                    <input
                      type="file"
                      className="hidden"
                      disabled={uploading}
                      onChange={handleAttachment}
                    />
                  </label>
                  <input
                    type="text"
                    value={draft}
                    onChange={(e) => setDraft(e.target.value)}
                    placeholder="Type a message..."
                    className="h-10 flex-1 rounded-md border border-agri-border bg-agri-ivory px-3.5 text-sm focus:border-agri-forest focus:bg-white focus:outline-none"
                  />
                  <Button
                    type="submit"
                    size="sm"
                    disabled={sending || !draft.trim()}
                    className="h-10 px-4"
                  >
                    <Send className="h-4 w-4" />
                    Send
                  </Button>
                </form>
              </>
            )}
          </section>
        </div>
      </div>
    </PortalShell>
  );
}
