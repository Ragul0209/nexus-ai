import type {
  CodeExplanation,
  CodeSymbol,
  Diagnosis,
  SchemaAnalysis,
  SqlDialect,
} from "../types/api";
import { api } from "./api";

export async function investigate(workspaceId: string, problem: string): Promise<Diagnosis> {
  const body = { workspace_id: workspaceId, problem };
  return (await api.post<Diagnosis>("/engineering/debug", body)).data;
}

export async function listSymbols(documentId: string): Promise<CodeSymbol[]> {
  return (await api.get<CodeSymbol[]>(`/documents/${documentId}/symbols`)).data;
}

export async function explainCode(
  documentId: string,
  symbol: string,
): Promise<CodeExplanation> {
  const body = { document_id: documentId, symbol };
  return (await api.post<CodeExplanation>("/engineering/explain-code", body)).data;
}

export interface SchemaInput {
  sql: string;
  dialect: SqlDialect;
  describe: boolean; // true: also ask the language model, which is slow
}

export async function analyseSchema(input: SchemaInput): Promise<SchemaAnalysis> {
  return (await api.post<SchemaAnalysis>("/engineering/analyse-schema", input)).data;
}
