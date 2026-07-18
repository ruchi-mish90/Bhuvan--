import { useEffect, useRef, useState } from "react";

const WS_BASE_URL = import.meta.env.VITE_WS_URL ?? "ws://localhost:8000/ws";

export interface RealtimeEvent<T = unknown> {
  event: "notification" | "alert" | "simulation_progress" | "dashboard_update" | "pong";
  data: T;
}

/**
 * Connects to /ws/notifications and exposes the latest message plus a
 * rolling log. Auto-reconnects with backoff on drop. Used by
 * NotificationPanel and anywhere that needs live simulation progress.
 */
export function useNotificationsSocket() {
  const [lastMessage, setLastMessage] = useState<RealtimeEvent | null>(null);
  const [connected, setConnected] = useState(false);
  const wsRef = useRef<WebSocket | null>(null);
  const attemptRef = useRef(0);

  useEffect(() => {
    let cancelled = false;

    function connect() {
      const ws = new WebSocket(`${WS_BASE_URL}/notifications`);
      wsRef.current = ws;

      ws.onopen = () => {
        if (cancelled) return;
        setConnected(true);
        attemptRef.current = 0;
      };

      ws.onmessage = (event) => {
        if (cancelled) return;
        try {
          const parsed = JSON.parse(event.data) as RealtimeEvent;
          setLastMessage(parsed);
        } catch {
          // ignore malformed frames
        }
      };

      ws.onclose = () => {
        if (cancelled) return;
        setConnected(false);
        const delay = Math.min(1000 * 2 ** attemptRef.current, 15000);
        attemptRef.current += 1;
        setTimeout(connect, delay);
      };

      ws.onerror = () => {
        ws.close();
      };
    }

    connect();
    return () => {
      cancelled = true;
      wsRef.current?.close();
    };
  }, []);

  return { lastMessage, connected };
}
