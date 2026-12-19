import { useCallback, useEffect, useRef, useState } from "react";
import { buildWebSocketUrl, getAccessToken } from "@/services/httpClient";

export type WebSocketStatus = "idle" | "connecting" | "open" | "closed" | "error";

export interface WebSocketEvent {
  type?: string;
  event?: string;
  conversationId?: number;
  message?: Record<string, unknown>;
  data?: Record<string, unknown>;
  [key: string]: unknown;
}

// Manage a native WebSocket connection to /api/v1/ws with automatic reconnect.
export function useWebSocket(options: {
  token: string | null;
  enabled?: boolean;
  onMessage?: (event: WebSocketEvent) => void;
}): {
  status: WebSocketStatus;
  sendJson: (payload: Record<string, unknown>) => boolean;
} {
  const { token, enabled = true, onMessage } = options;
  const [status, setStatus] = useState<WebSocketStatus>("idle");
  const wsRef = useRef<WebSocket | null>(null);
  const onMessageRef = useRef(onMessage);
  onMessageRef.current = onMessage;

  useEffect(() => {
    const activeToken = token || getAccessToken();
    if (!enabled || !activeToken) {
      setStatus("idle");
      return;
    }

    let cancelled = false;
    let reconnectTimer: ReturnType<typeof setTimeout> | null = null;
    let attempt = 0;

    // Open a WebSocket connection and attach lifecycle handlers.
    const connect = () => {
      if (cancelled) return;
      setStatus("connecting");
      const socket = new WebSocket(buildWebSocketUrl(activeToken));
      wsRef.current = socket;

      socket.onopen = () => {
        if (cancelled) return;
        attempt = 0;
        setStatus("open");
      };

      socket.onmessage = (evt) => {
        if (cancelled) return;
        try {
          const parsed = JSON.parse(evt.data) as WebSocketEvent;
          onMessageRef.current?.(parsed);
        } catch {
          // ignore non-JSON frames
        }
      };

      socket.onerror = () => {
        if (!cancelled) {
          setStatus("error");
        }
      };

      socket.onclose = () => {
        if (cancelled) return;
        setStatus("closed");
        const delayMs = Math.min(15000, 1000 * Math.pow(2, attempt));
        attempt += 1;
        reconnectTimer = setTimeout(connect, delayMs);
      };
    };

    connect();

    return () => {
      cancelled = true;
      if (reconnectTimer) clearTimeout(reconnectTimer);
      if (wsRef.current) {
        wsRef.current.close();
        wsRef.current = null;
      }
    };
  }, [token, enabled]);

  const sendJson = useCallback((payload: Record<string, unknown>): boolean => {
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify(payload));
      return true;
    }
    return false;
  }, []);

  return { status, sendJson };
}
