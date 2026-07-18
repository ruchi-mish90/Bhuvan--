import { useMutation, useQuery } from "@tanstack/react-query";
import apiClient from "../lib/apiClient";
import { ChatResponse } from "../types/api";

export interface SendChatPayload {
  message: string;
  session_id?: string;
  district_id?: string;
}

export async function sendChatMessage(payload: SendChatPayload): Promise<ChatResponse> {
  const { data } = await apiClient.post<ChatResponse>("/chat", payload);
  return data;
}

export async function fetchChatHistory(sessionId: string) {
  const { data } = await apiClient.get(`/chat/history`, { params: { session_id: sessionId } });
  return data;
}

export function useSendChatMessage() {
  return useMutation({ mutationFn: sendChatMessage });
}

export function useChatHistory(sessionId?: string) {
  return useQuery({
    queryKey: ["chat", "history", sessionId],
    queryFn: () => fetchChatHistory(sessionId as string),
    enabled: Boolean(sessionId),
  });
}
