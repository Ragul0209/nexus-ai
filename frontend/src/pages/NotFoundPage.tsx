import { Link } from "react-router";

export function NotFoundPage() {
  return (
    <main className="mx-auto max-w-sm px-4 py-24">
      <h1 className="text-2xl font-semibold">Page not found</h1>
      <Link to="/" className="mt-4 inline-block font-medium text-accent underline">
        Go to your workspaces
      </Link>
    </main>
  );
}
