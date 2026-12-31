import { Link, Navigate, NavLink, Outlet, useLocation } from "react-router";

import { useAuth } from "../context/AuthContext";
import { Button } from "./Button";

// The pages that are not about one workspace.
const LINKS = [
  { path: "/schema", label: "Schema" },
  { path: "/benchmark", label: "Benchmark" },
];

/**
 * The frame around every page that needs a login.
 * This is only for comfort: the backend checks every request itself.
 */
export function ProtectedLayout() {
  const { isLoggedIn, user, logout } = useAuth();
  const { pathname } = useLocation();
  if (!isLoggedIn) return <Navigate to="/login" replace state={{ from: pathname }} />;

  return (
    <div className="min-h-dvh">
      <header className="border-b border-line bg-panel">
        <div className="mx-auto flex max-w-5xl flex-wrap items-center gap-x-4 gap-y-2 px-4 py-3">
          <Link to="/" className="font-mono font-semibold tracking-wide text-accent">
            NEXUS AI
          </Link>
          {/* On a phone the links get a row of their own. */}
          <nav aria-label="Tools" className="flex gap-4 max-sm:order-last max-sm:w-full">
            {LINKS.map(({ path, label }) => (
              <NavLink
                key={path}
                to={path}
                className={({ isActive }) =>
                  `text-sm font-medium hover:underline ${isActive ? "text-accent" : "text-muted"}`
                }
              >
                {label}
              </NavLink>
            ))}
          </nav>
          <span className="ml-auto max-w-40 truncate text-sm text-muted">{user?.username}</span>
          <Button look="plain" onClick={logout}>
            Log out
          </Button>
        </div>
      </header>
      <main className="mx-auto max-w-5xl px-4 py-8">
        <Outlet />
      </main>
    </div>
  );
}
