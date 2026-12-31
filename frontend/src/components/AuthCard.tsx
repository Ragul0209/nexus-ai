import type { ReactNode } from "react";

/** The frame around the login and registration forms. */
export function AuthCard({ title, children }: { title: string; children: ReactNode }) {
  return (
    <main className="mx-auto flex min-h-dvh max-w-sm flex-col justify-center px-4 py-10">
      <p className="font-mono text-sm font-semibold tracking-wide text-accent">NEXUS AI</p>
      <h1 className="mt-1 mb-6 text-2xl font-semibold">{title}</h1>
      {children}
    </main>
  );
}
