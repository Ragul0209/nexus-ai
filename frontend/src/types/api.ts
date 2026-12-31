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
