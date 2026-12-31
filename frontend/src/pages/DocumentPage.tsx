import { Link, useParams } from "react-router";

import { Button } from "../components/Button";
import { LoadError } from "../components/LoadError";
import { StatusBadge } from "../components/StatusBadge";
import { useChunks, useDocument } from "../hooks/useDocuments";
import type { Chunk } from "../types/api";

function placeOf(chunk: Chunk): string {
  const parts = [`Piece ${chunk.chunk_index + 1}`];
  if (chunk.page_number !== null) parts.push(`page ${chunk.page_number}`);
  if (chunk.start_line !== null) parts.push(`lines ${chunk.start_line}–${chunk.end_line}`);
  return parts.join(" · ");
}

export function DocumentPage() {
  const { workspaceId, documentId } = useParams();
  const document = useDocument(documentId!);
  const chunks = useChunks(documentId!);
  const error = document.error ?? chunks.error;

  return (
    <>
      <Link to={`/workspaces/${workspaceId}`} className="text-sm text-muted hover:underline">
        ← Documents
      </Link>
      {document.data && (
        <div className="mt-1 flex flex-wrap items-center gap-3">
          <h1 className="font-mono text-xl font-semibold wrap-anywhere">
            {document.data.file_name}
          </h1>
          <StatusBadge status={document.data.versions[0]!.status} />
        </div>
      )}
      <p className="mt-2 text-muted">
        Search works with these pieces of the text. Neighbouring pieces can share some lines.
      </p>
      <div className="mt-6 space-y-4">
        {chunks.isPending && !error && <p className="text-muted">Loading…</p>}
        <LoadError
          error={error}
          onRetry={() => {
            void document.refetch();
            void chunks.refetch();
          }}
        />
        {chunks.data?.pages.flat().map((chunk) => (
          <article key={chunk.id} className="rounded-lg border border-line bg-panel">
            <h2 className="flex flex-wrap gap-x-3 border-b border-line px-4 py-2 text-sm text-muted">
              {placeOf(chunk)}
              {chunk.symbol && (
                <span className="font-mono wrap-anywhere text-ink">{chunk.symbol}</span>
              )}
            </h2>
            <pre className="p-4 font-mono text-sm wrap-anywhere whitespace-pre-wrap">
              {chunk.content}
            </pre>
          </article>
        ))}
        {chunks.hasNextPage && (
          <Button
            look="plain"
            disabled={chunks.isFetchingNextPage}
            onClick={() => chunks.fetchNextPage()}
          >
            {chunks.isFetchingNextPage ? "Loading…" : "Show more"}
          </Button>
        )}
      </div>
    </>
  );
}
