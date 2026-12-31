import { useMutation, useQuery } from "@tanstack/react-query";

import {
  analyseSchema,
  explainCode,
  investigate,
  listSymbols,
} from "../services/engineering";

// The tools are mutations although they change nothing: they are slow, so they
// must run only after a click, and never again by themselves.

export function useInvestigate(workspaceId: string) {
  return useMutation({ mutationFn: (problem: string) => investigate(workspaceId, problem) });
}

export function useSymbols(documentId: string) {
  return useQuery({
    queryKey: ["symbols", documentId],
    queryFn: () => listSymbols(documentId),
    enabled: documentId !== "",
  });
}

export function useExplainCode() {
  return useMutation({
    mutationFn: (input: { documentId: string; symbol: string }) =>
      explainCode(input.documentId, input.symbol),
  });
}

export function useAnalyseSchema() {
  return useMutation({ mutationFn: analyseSchema });
}
