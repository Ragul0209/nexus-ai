interface Place {
  page_number: number | null;
  start_line: number | null;
  end_line: number | null;
}

/** "page 3", "line 5" or "lines 5–9". Empty for Word files, which have neither. */
export function describePlace({ page_number, start_line, end_line }: Place): string {
  if (page_number !== null) return `page ${page_number}`;
  if (start_line === null) return "";
  return start_line === end_line ? `line ${start_line}` : `lines ${start_line}–${end_line}`;
}

export function linkToPiece(workspaceId: string, documentId: string, chunkId: string) {
  return `/workspaces/${workspaceId}/documents/${documentId}?piece=${chunkId}`;
}
