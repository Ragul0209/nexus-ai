import type { Dashboard } from "../types/api";
import { api } from "./api";

export async function getDashboard(): Promise<Dashboard> {
  return (await api.get<Dashboard>("/dashboard")).data;
}
