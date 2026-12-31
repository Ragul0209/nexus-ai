import { useState } from "react";
import { Link, useParams } from "react-router";

import { DocumentRow } from "../components/DocumentRow";
import { LoadError } from "../components/LoadError";
import { TextField } from "../components/TextField";
import { UploadPanel } from "../components/UploadPanel";
import { isBeingIndexed, useDocuments } from "../hooks/useDocuments";
import { useWorkspace } from "../hooks/useWorkspaces";

// With fewer documents, looking is faster than typing.
const SHOW_FILTER_FROM = 8;

export function DocumentsPage() {
  const workspaceId = useParams().workspaceId!;
  const workspace = useWorkspace(workspaceId);
  const { data: documents, error, isPending, refetch } = useDocuments(workspaceId);
  const [filter, setFilter] = useState("");

  if (workspace.error) {
    return <LoadError error={workspace.error} onRetry={() => workspace.refetch()} />;
  }
  const shown = documents?.filter((document) =>
    document.file_name.toLowerCase().includes(filter.trim().toLowerCase()),
  );
  const working = documents?.filter(isBeingIndexed).length ?? 0;

  return (
    <>
      <Link to="/" className="text-sm text-muted hover:underline">
        ← Workspaces
      </Link>
      <h1 className="mt-1 text-2xl font-semibold wrap-anywhere">
        {workspace.data?.name ?? "…"}
      </h1>
      <div className="mt-6 grid grid-cols-1 items-start gap-6 md:grid-cols-[minmax(0,1fr)_20rem]">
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
        {/* The key starts fresh in another workspace. */}
        <UploadPanel key={workspaceId} workspaceId={workspaceId} />
      </div>
    </>
  );
}
