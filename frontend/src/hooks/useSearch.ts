import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { clearSearches, listSearches, searchDocuments } from "../services/search";
import type { SearchMethod } from "../types/api";

const historyKey = (workspaceId: string) => ["search-history", workspaceId];

export interface SearchInput {
  question: string;
  method: SearchMethod;
  id: number; // a new one for every click on "Search"
}

export function useSearch(workspaceId: string, input: SearchInput | null) {
  const client = useQueryClient();
  return useQuery({
    queryKey: ["search", workspaceId, input],
    queryFn: async () => {
      const results = await searchDocuments(workspaceId, input!.question, input!.method);
      void client.invalidateQueries({ queryKey: historyKey(workspaceId) });
      return results;
    },
    enabled: input !== null,
    // Every request is saved in the history, so never repeat one unasked.
    staleTime: Infinity,
    retry: false,
  });
}

export function useSearchHistory(workspaceId: string) {
  return useQuery({
    queryKey: historyKey(workspaceId),
    queryFn: () => listSearches(workspaceId),
  });
}

export function useClearSearches(workspaceId: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: () => clearSearches(workspaceId),
    onSettled: () => client.invalidateQueries({ queryKey: historyKey(workspaceId) }),
  });
}
