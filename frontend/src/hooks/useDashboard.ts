import { useQuery } from "@tanstack/react-query";

import { getDashboard } from "../services/dashboard";

export function useDashboard() {
  return useQuery({
    // It starts with "workspaces", so it is loaded again whenever one is
    // created or deleted.
    queryKey: ["workspaces", "dashboard"],
    queryFn: getDashboard,
    refetchInterval: ({ state }) => (state.data?.waiting ? 5000 : false),
  });
}
