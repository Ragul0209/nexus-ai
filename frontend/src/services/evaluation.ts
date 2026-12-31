import type { BenchmarkResults } from "../types/api";
import { api } from "./api";

export async function getBenchmarkResults(): Promise<BenchmarkResults> {
  return (await api.get<BenchmarkResults>("/evaluation/results")).data;
}
