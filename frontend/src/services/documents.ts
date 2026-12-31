import type { Chunk, WorkspaceDocument } from "../types/api";
import { api } from "./api";

export const CHUNKS_PER_PAGE = 50;

export async function listDocuments(workspaceId: string): Promise<WorkspaceDocument[]> {
  const params = { workspace_id: workspaceId };
  return (await api.get<WorkspaceDocument[]>("/documents", { params })).data;
}

export async function getDocument(id: string): Promise<WorkspaceDocument> {
  return (await api.get<WorkspaceDocument>(`/documents/${id}`)).data;
}

export async function uploadDocument(workspaceId: string, file: File, folder: string) {
  const form = new FormData();
  form.append("file", file);
  const params = { workspace_id: workspaceId, folder };
  await api.post("/documents/upload", form, { params });
}

export async function reindexDocument(id: string): Promise<void> {
  await api.post(`/documents/${id}/reindex`);
}

export async function deleteDocument(id: string): Promise<void> {
  await api.delete(`/documents/${id}`);
}

export async function listChunks(id: string, offset: number): Promise<Chunk[]> {
  const params = { limit: CHUNKS_PER_PAGE, offset };
  return (await api.get<Chunk[]>(`/documents/${id}/chunks`, { params })).data;
}
