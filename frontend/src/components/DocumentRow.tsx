import { useState } from "react";
import { Link } from "react-router";

import { isBeingIndexed, useDeleteDocument, useReindexDocument } from "../hooks/useDocuments";
import { formatSize } from "../services/files";
import type { WorkspaceDocument } from "../types/api";
import { Button } from "./Button";
import { ConfirmDelete } from "./ConfirmDelete";
import { ErrorMessage } from "./ErrorMessage";
import { StatusBadge } from "./StatusBadge";

export function DocumentRow({ document }: { document: WorkspaceDocument }) {
  const [isAsking, setIsAsking] = useState(false);
  const reindex = useReindexDocument(document.workspace_id);
  const remove = useDeleteDocument(document.workspace_id);
  const current = document.versions[0]!;
  const facts = [
    formatSize(current.file_size),
    current.text_page_count !== null && `${current.text_page_count} pages with text`,
    current.version_number > 1 && `version ${current.version_number}`,
    new Date(current.created_at).toLocaleString(undefined, {
      dateStyle: "medium",
      timeStyle: "short",
    }),
  ].filter(Boolean);

  return (
    <li className="p-4">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-3">
        <div className="min-w-0 flex-1 basis-60">
          <Link
            to={`/workspaces/${document.workspace_id}/documents/${document.id}`}
            className="font-mono text-sm font-medium wrap-anywhere text-accent hover:underline"
          >
            {document.file_name}
          </Link>
          <p className="mt-1 text-sm text-muted">{facts.join(" · ")}</p>
        </div>
        <StatusBadge status={current.status} />
        <div className="flex gap-2">
          <Button
            look="plain"
            aria-label={`Index ${document.file_name} again`}
            disabled={reindex.isPending || isBeingIndexed(document)}
            onClick={() => reindex.mutate(document.id)}
          >
            {current.status === "failed" ? "Try again" : "Reindex"}
          </Button>
          <Button
            look="plain"
            aria-label={`Delete ${document.file_name}`}
            disabled={isAsking}
            onClick={() => setIsAsking(true)}
          >
            Delete
          </Button>
        </div>
      </div>
      {current.status === "failed" && (
        <p className="mt-3 text-sm text-danger">
          Indexing failed, so meaning search cannot find this document. Check that Docker with
          Qdrant is running, then try again.
        </p>
      )}
      {reindex.error && (
        <div className="mt-3">
          <ErrorMessage error={reindex.error} />
        </div>
      )}
      {isAsking && (
        <ConfirmDelete
          warning="This deletes the document with all its versions. It cannot be undone."
          label="Delete document"
          isPending={remove.isPending}
          error={remove.error}
          onConfirm={() => remove.mutate(document.id)}
          onCancel={() => {
            setIsAsking(false);
            remove.reset();
          }}
        />
      )}
    </li>
  );
}
