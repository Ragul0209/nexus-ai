import { useQuery } from "@tanstack/react-query";

import { getBenchmarkResults } from "../services/evaluation";

export function useBenchmarkResults() {
  return useQuery({ queryKey: ["benchmark"], queryFn: getBenchmarkResults });
}
