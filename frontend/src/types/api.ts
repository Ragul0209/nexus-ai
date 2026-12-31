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

export interface RecentConversation {
  id: string;
  title: string;
  updated_at: string;
  workspace_id: string;
  workspace_name: string;
}

export interface Activity {
  kind: "upload" | "search";
  text: string; // the file name or the question
  created_at: string;
  workspace_id: string;
  workspace_name: string;
  document_id: string | null; // uploads only
}

export interface Dashboard {
  workspaces: number;
  documents: number;
  indexed: number;
  waiting: number;
  failed: number;
  recent_conversations: RecentConversation[];
  recent_activity: Activity[]; // newest first
}

export interface ErrorLocation {
  file_name: string;
  line: number;
  code: string;
  function: string | null;
  symbol: string | null;
}

export interface PossibleCause {
  cause: string;
  supported: boolean; // false: a guess, without a quote from your files
  citations: Citation[];
}

export interface Diagnosis {
  // Facts, read from the error and checked against the uploaded files.
  error_type: string | null;
  error_message: string | null;
  locations: ErrorLocation[]; // the first one is closest to the error
  // Ideas of the language model.
  diagnosed: boolean; // false: the workspace has nothing about this error
  explanation: string;
  possible_causes: PossibleCause[]; // supported ones first
  steps: string[];
  missing_information: string[];
}

export interface CodeSymbol {
  name: string; // "function", "Class" or "Class.method"
  kind: "function" | "method" | "class";
  signature: string;
  docstring: string | null;
  start_line: number;
  end_line: number;
}

export interface ExplanationStep {
  explanation: string;
  start_line: number | null; // null: the model did not quote a real line
  end_line: number | null;
}

export interface CodeExplanation {
  // Facts, read from the file.
  file_name: string;
  symbol: CodeSymbol;
  start_line: number;
  end_line: number;
  code: string;
  used: { file_name: string; name: string; start_line: number; end_line: number }[];
  is_complete: boolean; // false: too long, so the end is not explained
  // Written by the language model.
  summary: string;
  steps: ExplanationStep[];
  result: string;
}

export type SqlDialect = "postgres" | "mysql" | "sqlite";

export interface SchemaTable {
  name: string;
  columns: { name: string; type: string; nullable: boolean; default: string | null }[];
  primary_key: string[];
  unique_keys: string[][];
  foreign_keys: { columns: string[]; table: string; target_columns: string[] }[];
  indexes: { name: string | null; columns: string[]; is_complete: boolean }[];
  purpose: string | null; // written by the language model
}

export interface SchemaRelationship {
  kind: "one-to-one" | "many-to-one" | "many-to-many";
  from_table: string;
  from_columns: string[];
  to_table: string;
  to_columns: string[];
  is_optional: boolean;
  through: string | null; // many-to-many only: the table in between
}

export interface SchemaFinding {
  severity: "problem" | "hint";
  rule: string;
  table: string;
  columns: string[];
  message: string;
}

export interface SchemaAnalysis {
  // Facts, read from the SQL.
  tables: SchemaTable[];
  relationships: SchemaRelationship[];
  findings: SchemaFinding[]; // problems first
  ignored_count: number;
  ignored: string[]; // the start of the first of them
  // Written by the language model.
  summary: string | null;
  summary_is_complete: boolean;
  description_error: string | null;
}

export type QuestionKind = "conceptual" | "keyword" | "api" | "code";

/** Averages over the questions. Everything but the time is from 0 to 1. */
export interface Scores {
  questions: number;
  first_is_correct: number;
  found_in_top_5: number;
  recall_at_5: number;
  precision_at_5: number;
  mrr_at_10: number;
  ndcg_at_10: number;
  found_in_chat_text: number;
  median_ms: number;
}

export interface MethodResult {
  method: SearchMethod;
  overall: Scores;
  by_kind: Partial<Record<QuestionKind, Scores>>;
}

export interface RetrievalReport {
  created_at: string;
  commit: string;
  documents: number;
  chunks: number;
  methods: MethodResult[];
  questions: {
    id: number;
    question: string;
    correct_chunks: number;
    ranks: Partial<Record<SearchMethod, number[]>>; // correct results in the top 10
  }[];
}

export interface AnswerReport {
  created_at: string;
  commit: string;
  model: string;
  summary: {
    answerable: number;
    answered: number;
    with_key_facts: number; // of the answered ones
    citations: number;
    correct_citations: number;
    unanswerable: number;
    correctly_refused: number;
    median_seconds: number;
  };
  answers: {
    id: number;
    kind: QuestionKind | "no_answer"; // no_answer: refusing is correct
    question: string;
    expected_answer: string;
    answered: boolean;
    answer: string;
    has_key_facts: boolean | null;
    citations: number;
    correct_citations: number;
    proof_was_read: boolean | null;
    seconds: number;
  }[];
}

export interface BenchmarkResults {
  retrieval: RetrievalReport | null; // null: never run
  answers: AnswerReport | null;
}
