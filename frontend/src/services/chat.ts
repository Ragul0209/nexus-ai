import type { Conversation, ConversationDetail } from "../types/api";
import { api } from "./api";

export const CONVERSATIONS_PER_PAGE = 30;

/** Answers and saves a question. Without a conversation it starts a new one. */
export async function askQuestion(
  workspaceId: string,
  conversationId: string | undefined,
  question: string,
): Promise<string> {
  const { data } = await api.post<{ conversation_id: string }>("/chat", {
    workspace_id: workspaceId,
    conversation_id: conversationId ?? null,
    question,
  });
  return data.conversation_id;
}

export async function listConversations(
  workspaceId: string,
  offset: number,
): Promise<Conversation[]> {
  const params = { workspace_id: workspaceId, limit: CONVERSATIONS_PER_PAGE, offset };
  return (await api.get<Conversation[]>("/conversations", { params })).data;
}

export async function getConversation(id: string): Promise<ConversationDetail> {
  return (await api.get<ConversationDetail>(`/conversations/${id}`)).data;
}

export async function renameConversation(id: string, title: string): Promise<void> {
  await api.patch(`/conversations/${id}`, { title });
}

export async function deleteConversation(id: string): Promise<void> {
  await api.delete(`/conversations/${id}`);
}
