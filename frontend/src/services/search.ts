import type { SearchHistoryItem, SearchMethod, SearchResult } from "../types/api";
import { api } from "./api";

export async function searchDocuments(
  workspaceId: string,
  question: string,
  method: SearchMethod,
): Promise<SearchResult[]> {
  const body = { workspace_id: workspaceId, question, method, limit: 20 };
  return (await api.post<{ results: SearchResult[] }>("/search", body)).data.results;
}

export async function listSearches(workspaceId: string): Promise<SearchHistoryItem[]> {
  const params = { workspace_id: workspaceId, limit: 20 };
  return (await api.get<SearchHistoryItem[]>("/search/history", { params })).data;
}

export async function clearSearches(workspaceId: string): Promise<void> {
  await api.delete("/search/history", { params: { workspace_id: workspaceId } });
}
