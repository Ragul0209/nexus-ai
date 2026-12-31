import { Button } from "../components/Button";
import { ErrorMessage } from "../components/ErrorMessage";
import { NewWorkspaceForm } from "../components/NewWorkspaceForm";
import { WorkspaceCard } from "../components/WorkspaceCard";
import { useWorkspaces } from "../hooks/useWorkspaces";

export function WorkspacesPage() {
  const { data: workspaces, error, isPending, refetch } = useWorkspaces();

  return (
    <>
      <h1 className="text-2xl font-semibold">Workspaces</h1>
      <p className="mt-1 text-muted">
        A workspace holds the documents and code of one project.
      </p>
      <div className="mt-6 grid grid-cols-1 items-start gap-6 md:grid-cols-[minmax(0,1fr)_20rem]">
        <section aria-label="Your workspaces">
          {isPending && <p className="text-muted">Loading…</p>}
          {error && (
            <div className="space-y-3">
              <ErrorMessage error={error} />
              <Button look="plain" onClick={() => refetch()}>
                Try again
              </Button>
            </div>
          )}
          {workspaces?.length === 0 && (
            <p className="rounded-lg border border-dashed border-line p-6 text-muted">
              You have no workspace yet. Create one to start.
            </p>
          )}
          <ul className="space-y-3">
            {workspaces?.map((workspace) => (
              <WorkspaceCard key={workspace.id} workspace={workspace} />
            ))}
          </ul>
        </section>
        <NewWorkspaceForm />
      </div>
    </>
  );
}
