import {
  useInfiniteQuery,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

import * as chat from "../services/chat";

const listKey = (workspaceId: string) => ["conversations", workspaceId];
const detailKey = (id: string) => ["conversation", id];

export function useConversations(workspaceId: string) {
  return useInfiniteQuery({
    queryKey: listKey(workspaceId),
    queryFn: ({ pageParam }) => chat.listConversations(workspaceId, pageParam),
    initialPageParam: 0,
    getNextPageParam: (last, all) =>
      last.length === chat.CONVERSATIONS_PER_PAGE
        ? all.length * chat.CONVERSATIONS_PER_PAGE
        : undefined,
  });
}

export function useConversation(id: string | undefined) {
  return useQuery({
    queryKey: detailKey(id ?? ""),
    queryFn: () => chat.getConversation(id!),
    enabled: id !== undefined,
  });
}

/** Gives the ID of the conversation, which is new for the first question. */
export function useAsk(workspaceId: string, conversationId: string | undefined) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (question: string) =>
      chat.askQuestion(workspaceId, conversationId, question),
    onSuccess: async (id) => {
      void client.invalidateQueries({ queryKey: listKey(workspaceId) });
      // Load the new messages before the "waiting" text disappears.
      await client.prefetchQuery({
        queryKey: detailKey(id),
        queryFn: () => chat.getConversation(id),
      });
    },
  });
}

export function useRenameConversation(workspaceId: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ id, title }: { id: string; title: string }) =>
      chat.renameConversation(id, title),
    onSettled: () => client.invalidateQueries({ queryKey: listKey(workspaceId) }),
  });
}

export function useDeleteConversation(workspaceId: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: chat.deleteConversation,
    onSettled: () => client.invalidateQueries({ queryKey: listKey(workspaceId) }),
  });
}
