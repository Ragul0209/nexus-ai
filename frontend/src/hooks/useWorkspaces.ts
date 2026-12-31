import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import {
  createWorkspace,
  deleteWorkspace,
  getWorkspace,
  listWorkspaces,
} from "../services/workspaces";

const KEY = ["workspaces"];

export function useWorkspaces() {
  return useQuery({ queryKey: KEY, queryFn: listWorkspaces });
}

export function useCreateWorkspace() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: createWorkspace,
    // Load the list again, so it always shows what the server has.
    onSuccess: () => client.invalidateQueries({ queryKey: KEY }),
  });
}

export function useDeleteWorkspace() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: deleteWorkspace,
    // Also after an error: perhaps it was already deleted in another tab.
    onSettled: () => client.invalidateQueries({ queryKey: KEY }),
  });
}

export function useWorkspace(id: string) {
  return useQuery({ queryKey: [...KEY, id], queryFn: () => getWorkspace(id) });
}
