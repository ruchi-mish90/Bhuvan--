import { useEffect, useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import apiClient from "../lib/apiClient";
import { useNotificationsSocket } from "./useNotificationsSocket";

export interface NotificationOut {
  id: string;
  type: "alert" | "simulation" | "report" | "system";
  title: string;
  message: string;
  is_read: boolean;
  created_at: string;
  updated_at: string;
}

export async function fetchNotifications(): Promise<NotificationOut[]> {
  const { data } = await apiClient.get<NotificationOut[]>("/notifications");
  return data;
}

/**
 * Real notifications: seeds from GET /api/notifications (requires a signed-in
 * session), then merges in live pushes from the /ws/notifications socket as
 * they arrive, newest first. Replaces the old hardcoded data/alerts.ts list.
 */
export function useNotifications() {
  const query = useQuery({
    queryKey: ["notifications"],
    queryFn: fetchNotifications,
    retry: false, // a 401 (not signed in) shouldn't retry-loop
  });

  const { lastMessage } = useNotificationsSocket();
  const [live, setLive] = useState<NotificationOut[]>([]);

  useEffect(() => {
    if (lastMessage?.event !== "notification") return;
    const payload = lastMessage.data as Partial<NotificationOut> & { id: string; title: string; message: string };
    setLive((prev) => [
      {
        id: payload.id,
        type: (payload.type as NotificationOut["type"]) ?? "system",
        title: payload.title,
        message: payload.message,
        is_read: false,
        created_at: new Date().toISOString(),
        updated_at: new Date().toISOString(),
      },
      ...prev,
    ]);
  }, [lastMessage]);

  const notifications = useMemo(() => {
    const seen = new Set<string>();
    const merged = [...live, ...(query.data ?? [])];
    return merged.filter((n) => (seen.has(n.id) ? false : (seen.add(n.id), true)));
  }, [live, query.data]);

  return { ...query, data: notifications };
}
