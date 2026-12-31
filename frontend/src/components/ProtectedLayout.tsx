import { Link, Navigate, Outlet, useLocation } from "react-router";

import { useAuth } from "../context/AuthContext";
import { Button } from "./Button";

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
        <div className="mx-auto flex max-w-5xl items-center gap-4 px-4 py-3">
          <Link to="/" className="font-mono font-semibold tracking-wide text-accent">
            NEXUS AI
          </Link>
          <span className="ml-auto truncate text-sm text-muted">{user?.username}</span>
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
