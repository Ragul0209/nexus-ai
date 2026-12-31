import { useState } from "react";
import { useParams } from "react-router";

import { DocumentRow } from "../components/DocumentRow";
import { LoadError } from "../components/LoadError";
import { TextField } from "../components/TextField";
import { UploadPanel } from "../components/UploadPanel";
import { isBeingIndexed, useDocuments } from "../hooks/useDocuments";

// With fewer documents, looking is faster than typing.
const SHOW_FILTER_FROM = 8;

export function DocumentsPage() {
  const workspaceId = useParams().workspaceId!;
  const { data: documents, error, isPending, refetch } = useDocuments(workspaceId);
  const [filter, setFilter] = useState("");

  const shown = documents?.filter((document) =>
    document.file_name.toLowerCase().includes(filter.trim().toLowerCase()),
  );
  const working = documents?.filter(isBeingIndexed).length ?? 0;

  return (
    <div className="grid grid-cols-1 items-start gap-6 md:grid-cols-[minmax(0,1fr)_20rem]">
      <section aria-label="Documents" className="space-y-3 max-md:order-last">
        {isPending && <p className="text-muted">Loading…</p>}
        <LoadError error={error} onRetry={() => refetch()} />
        {documents?.length === 0 && (
          <p className="rounded-lg border border-dashed border-line p-6 text-muted">
            There are no documents yet. Add some to ask questions about them.
          </p>
        )}
        {documents && documents.length > 0 && (
          <>
            <p className="text-sm text-muted">
              {documents.length} {documents.length === 1 ? "document" : "documents"}
              {working > 0 && `, ${working} still being indexed`}
            </p>
            {documents.length >= SHOW_FILTER_FROM && (
              <TextField
                label="Find by name"
                type="search"
                value={filter}
                onChange={(event) => setFilter(event.target.value)}
              />
            )}
            {shown!.length > 0 ? (
              <ul className="divide-y divide-line rounded-lg border border-line bg-panel">
                {shown!.map((document) => (
                  <DocumentRow key={document.id} document={document} />
                ))}
              </ul>
            ) : (
              <p className="text-muted">No document has this name.</p>
            )}
          </>
        )}
      </section>
      <UploadPanel workspaceId={workspaceId} />
    </div>
  );
}
