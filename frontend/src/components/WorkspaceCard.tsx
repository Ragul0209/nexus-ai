import { useState } from "react";

import { useDeleteWorkspace } from "../hooks/useWorkspaces";
import type { Workspace } from "../types/api";
import { Button } from "./Button";
import { ErrorMessage } from "./ErrorMessage";

export function WorkspaceCard({ workspace }: { workspace: Workspace }) {
  const [isAsking, setIsAsking] = useState(false);
  const remove = useDeleteWorkspace();
  const created = new Date(workspace.created_at).toLocaleDateString(undefined, {
    dateStyle: "medium",
  });

  return (
    <li className="rounded-lg border border-line bg-panel p-4">
      <div className="flex items-start gap-4">
        <div className="min-w-0 flex-1">
          <h2 className="font-semibold wrap-anywhere">{workspace.name}</h2>
          {workspace.description && (
            <p className="mt-1 text-sm wrap-anywhere whitespace-pre-line text-muted">
              {workspace.description}
            </p>
          )}
          <p className="mt-2 text-sm text-muted">Created {created}</p>
        </div>
        {!isAsking && (
          <Button
            look="plain"
            aria-label={`Delete ${workspace.name}`}
            onClick={() => setIsAsking(true)}
          >
            Delete
          </Button>
        )}
      </div>
      {isAsking && (
        <div className="mt-4 space-y-3 border-t border-line pt-4">
          <p className="text-sm">
            This deletes the workspace with all its documents and conversations. It cannot
            be undone.
          </p>
          <ErrorMessage error={remove.error} />
          <div className="flex gap-2">
            <Button
              look="danger"
              disabled={remove.isPending}
              onClick={() => remove.mutate(workspace.id)}
            >
              {remove.isPending ? "Deleting…" : "Delete workspace"}
            </Button>
            <Button
              look="plain"
              autoFocus
              disabled={remove.isPending}
              onClick={() => {
                setIsAsking(false);
                remove.reset();
              }}
            >
              Cancel
            </Button>
          </div>
        </div>
      )}
    </li>
  );
}
