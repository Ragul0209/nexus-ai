import { useEffect } from "react";
import { Link, useParams, useSearchParams } from "react-router";

import { Button } from "../components/Button";
import { LoadError } from "../components/LoadError";
import { StatusBadge } from "../components/StatusBadge";
import { useChunks, useDocument } from "../hooks/useDocuments";
import { describePlace } from "../services/places";
import type { Chunk } from "../types/api";

function placeOf(chunk: Chunk): string {
  return [`Piece ${chunk.chunk_index + 1}`, describePlace(chunk)].filter(Boolean).join(" · ");
}

export function DocumentPage() {
  const { workspaceId, documentId } = useParams();
  const document = useDocument(documentId!);
  const chunks = useChunks(documentId!);
  const error = document.error ?? chunks.error;

  // A citation or search result leads to one piece, perhaps far down.
  const wanted = useSearchParams()[0].get("piece");
  const isFound = chunks.data?.pages.flat().some((chunk) => chunk.id === wanted) ?? false;
  const { hasNextPage, isFetchingNextPage, fetchNextPage } = chunks;
  const isSearching = wanted !== null && !isFound && hasNextPage && !chunks.error;
  const loadedParts = chunks.data?.pages.length;
  useEffect(() => {
    if (isSearching && !isFetchingNextPage) void fetchNextPage();
    // loadedParts: look again after each part, however fast it arrived.
  }, [isSearching, isFetchingNextPage, fetchNextPage, loadedParts]);
  useEffect(() => {
    if (wanted && isFound) {
      window.document.getElementById(wanted)?.scrollIntoView?.({ block: "center" });
    }
  }, [wanted, isFound]);

  return (
    <>
      <Link to={`/workspaces/${workspaceId}`} className="text-sm text-muted hover:underline">
        ← Documents
      </Link>
      {document.data && (
        <div className="mt-1 flex flex-wrap items-center gap-3">
          <h2 className="font-mono text-xl font-semibold wrap-anywhere">
            {document.data.file_name}
          </h2>
          <StatusBadge status={document.data.versions[0]!.status} />
          {document.data.file_type === "py" && (
            <Link
              to={`/workspaces/${workspaceId}/explain?document=${documentId}`}
              className="text-sm font-medium text-accent hover:underline"
            >
              Explain this code
            </Link>
          )}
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
        {wanted && chunks.data && !isFound && !isSearching && !error && (
          <p role="status" className="text-danger">
            The piece you were looking for no longer exists. The document was changed.
          </p>
        )}
        {chunks.data?.pages.flat().map((chunk) => (
          <article
            key={chunk.id}
            id={chunk.id}
            aria-current={chunk.id === wanted || undefined}
            className={`rounded-lg border bg-panel ${
              chunk.id === wanted ? "border-accent ring-2 ring-accent" : "border-line"
            }`}
          >
            <h3 className="flex flex-wrap gap-x-3 border-b border-line px-4 py-2 text-sm text-muted">
              {placeOf(chunk)}
              {chunk.symbol && (
                <span className="font-mono wrap-anywhere text-ink">{chunk.symbol}</span>
              )}
            </h3>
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
