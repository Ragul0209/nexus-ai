import {
  useInfiniteQuery,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

import {
  CHUNKS_PER_PAGE,
  deleteDocument,
  getDocument,
  listChunks,
  listDocuments,
  reindexDocument,
} from "../services/documents";
import type { WorkspaceDocument } from "../types/api";

const CHECK_EVERY_MS = 2000;

export const documentsKey = (workspaceId: string) => ["documents", workspaceId];

export function isBeingIndexed(document: WorkspaceDocument): boolean {
  const status = document.versions[0]?.status;
  return status === "chunked" || status === "indexing";
}

export function useDocuments(workspaceId: string) {
  return useQuery({
    queryKey: documentsKey(workspaceId),
    queryFn: () => listDocuments(workspaceId),
    // Indexing happens in the background, so ask again until it is finished.
    refetchInterval: ({ state }) =>
      state.data?.some(isBeingIndexed) ? CHECK_EVERY_MS : false,
  });
}

export function useReindexDocument(workspaceId: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: reindexDocument,
    onSettled: () => client.invalidateQueries({ queryKey: documentsKey(workspaceId) }),
  });
}

export function useDeleteDocument(workspaceId: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: deleteDocument,
    onSettled: () => client.invalidateQueries({ queryKey: documentsKey(workspaceId) }),
  });
}

export function useDocument(id: string) {
  return useQuery({ queryKey: ["document", id], queryFn: () => getDocument(id) });
}

export function useChunks(documentId: string) {
  return useInfiniteQuery({
    queryKey: ["chunks", documentId],
    queryFn: ({ pageParam }) => listChunks(documentId, pageParam),
    initialPageParam: 0,
    getNextPageParam: (last, all) =>
      last.length === CHUNKS_PER_PAGE ? all.length * CHUNKS_PER_PAGE : undefined,
  });
}
