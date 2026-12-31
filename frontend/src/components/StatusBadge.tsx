import type { VersionStatus } from "../types/api";

const LABELS: Record<VersionStatus, string> = {
  chunked: "Waiting",
  indexing: "Indexing…",
  indexed: "Ready",
  failed: "Failed",
  replaced: "Replaced",
};

const STYLES: Record<VersionStatus, string> = {
  chunked: "border-line text-muted",
  indexing: "border-accent text-accent",
  indexed: "border-accent bg-accent text-on-accent",
  failed: "border-danger bg-danger-soft text-danger",
  replaced: "border-line text-muted",
};

export function StatusBadge({ status }: { status: VersionStatus }) {
  return (
    <span
      className={`inline-block rounded-full border px-2.5 py-0.5 text-xs font-medium ${STYLES[status]}`}
    >
      {LABELS[status]}
    </span>
  );
}
