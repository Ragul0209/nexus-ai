import { useState } from "react";
import { Link } from "react-router";

import { useDeleteWorkspace } from "../hooks/useWorkspaces";
import type { Workspace } from "../types/api";
import { Button } from "./Button";
import { ConfirmDelete } from "./ConfirmDelete";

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
          <h2 className="font-semibold wrap-anywhere">
            <Link to={`/workspaces/${workspace.id}`} className="text-accent hover:underline">
              {workspace.name}
            </Link>
          </h2>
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
        <ConfirmDelete
          warning="This deletes the workspace with all its documents and conversations. It cannot be undone."
          label="Delete workspace"
          isPending={remove.isPending}
          error={remove.error}
          onConfirm={() => remove.mutate(workspace.id)}
          onCancel={() => {
            setIsAsking(false);
            remove.reset();
          }}
        />
      )}
    </li>
  );
}
