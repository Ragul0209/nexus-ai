import { Link } from "react-router";

import { describePlace, linkToPiece } from "../services/places";
import type { Citation } from "../types/api";

interface Props {
  workspaceId: string;
  citations: Citation[];
}

export function CitationList({ workspaceId, citations }: Props) {
  if (citations.length === 0) return null;
  return (
    <section aria-label="Sources" className="mt-4 border-t border-line pt-3">
      <h3 className="text-sm font-medium">Sources</h3>
      <ol className="mt-2 space-y-3">
        {citations.map((citation) => (
          <li key={citation.number} className="text-sm">
            <Link
              to={linkToPiece(workspaceId, citation.document_id, citation.chunk_id)}
              className="font-mono wrap-anywhere text-accent hover:underline"
            >
              {citation.file_name}
            </Link>{" "}
            <span className="text-muted">
              {[describePlace(citation), citation.symbol].filter(Boolean).join(" · ")}
            </span>
            <blockquote className="mt-1 border-l-2 border-line pl-3 font-mono text-xs wrap-anywhere whitespace-pre-wrap text-muted">
              {citation.quote}
            </blockquote>
          </li>
        ))}
      </ol>
    </section>
  );
}
