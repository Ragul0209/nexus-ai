import { Link, NavLink, Outlet, useParams } from "react-router";

import { useWorkspace } from "../hooks/useWorkspaces";
import { LoadError } from "./LoadError";

const TABS = [
  { path: "", label: "Documents" },
  { path: "/chat", label: "Chat" },
  { path: "/search", label: "Search" },
];

/** The name and the tabs above every page of one workspace. */
export function WorkspaceLayout() {
  const { workspaceId } = useParams();
  const { data: workspace, error, refetch } = useWorkspace(workspaceId!);
  if (error) return <LoadError error={error} onRetry={() => refetch()} />;

  return (
    <>
      <Link to="/" className="text-sm text-muted hover:underline">
        ← Workspaces
      </Link>
      <h1 className="mt-1 text-2xl font-semibold wrap-anywhere">{workspace?.name ?? "…"}</h1>
      <nav aria-label="Workspace" className="mt-4 mb-6 flex gap-6 border-b border-line">
        {TABS.map(({ path, label }) => (
          <NavLink
            key={label}
            to={`/workspaces/${workspaceId}${path}`}
            end={path === ""}
            className={({ isActive }) =>
              `-mb-px border-b-2 py-2 text-sm font-medium ${
                isActive ? "border-accent text-accent" : "border-transparent text-muted"
              }`
            }
          >
            {label}
          </NavLink>
        ))}
      </nav>
      {/* The key starts every page fresh in another workspace. */}
      <Outlet key={workspaceId} />
    </>
  );
}
