// The shapes that the backend sends. See backend/app/schemas.

export interface User {
  id: string;
  username: string;
  email: string;
  created_at: string;
}

export interface Workspace {
  id: string;
  name: string;
  description: string | null;
  created_at: string;
}

export type VersionStatus = "chunked" | "indexing" | "indexed" | "failed" | "replaced";

export interface DocumentVersion {
  version_number: number;
  status: VersionStatus;
  file_size: number;
  text_page_count: number | null; // PDF only
  character_count: number;
  created_at: string;
}

/** Not called Document, because the browser already has something with that name. */
export interface WorkspaceDocument {
  id: string;
  workspace_id: string;
  file_name: string;
  file_type: string;
  created_at: string;
  versions: DocumentVersion[]; // newest first, never empty
}

export interface Chunk {
  id: string;
  chunk_index: number;
  page_number: number | null;
  start_line: number | null;
  end_line: number | null;
  symbol: string | null;
  token_count: number;
  content: string;
}

export interface Citation {
  number: number;
  file_name: string;
  page_number: number | null;
  start_line: number | null;
  end_line: number | null;
  symbol: string | null;
  quote: string;
  document_id: string;
  chunk_id: string;
}

export interface Conversation {
  id: string;
  workspace_id: string;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  answered: boolean | null; // answers only
  standalone_question: string | null; // how a follow-up question was understood
  citations: Citation[];
  created_at: string;
}

export interface ConversationDetail extends Conversation {
  messages: Message[]; // oldest first
}

export type SearchMethod = "dense" | "keyword" | "hybrid" | "reranked";

export interface SearchResult {
  score: number;
  dense_rank: number | null;
  keyword_rank: number | null;
  hybrid_rank: number | null;
  file_name: string;
  page_number: number | null;
  start_line: number | null;
  end_line: number | null;
  symbol: string | null;
  content: string;
  chunk_id: string;
  document_id: string;
}

export interface SearchHistoryItem {
  id: string;
  question: string;
  method: SearchMethod;
  result_count: number;
  latency_ms: number;
  created_at: string;
}
