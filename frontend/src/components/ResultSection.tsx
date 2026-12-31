import type { ReactNode } from "react";

interface Props {
  title: string;
  /** Where this comes from, so that facts and ideas are never mixed up. */
  origin: "facts" | "model";
  children: ReactNode;
}

const ORIGINS = {
  facts: "Found by our own code, not by the language model.",
  model: "Written by the language model. It can be wrong, so check it.",
};

export function ResultSection({ title, origin, children }: Props) {
  return (
    <section aria-label={title} className="rounded-lg border border-line bg-panel p-4">
      <h2 className="font-semibold">{title}</h2>
      <p className="text-sm text-muted">{ORIGINS[origin]}</p>
      <div className="mt-4 space-y-4">{children}</div>
    </section>
  );
}
