import type { Workspace } from "../types/api";
import { api } from "./api";

export async function listWorkspaces(): Promise<Workspace[]> {
  return (await api.get<Workspace[]>("/workspaces")).data;
}

export async function createWorkspace(input: {
  name: string;
  description: string | null;
}): Promise<Workspace> {
  return (await api.post<Workspace>("/workspaces", input)).data;
}

export async function deleteWorkspace(id: string): Promise<void> {
  await api.delete(`/workspaces/${id}`);
}

export async function getWorkspace(id: string): Promise<Workspace> {
  return (await api.get<Workspace>(`/workspaces/${id}`)).data;
}
