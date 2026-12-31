import { Link } from "react-router";

import { useDashboard } from "../hooks/useDashboard";
import type { Activity } from "../types/api";
import { LoadError } from "./LoadError";

/** The numbers at the top of the home page. */
export function HomeNumbers() {
  const { data, error, refetch } = useDashboard();
  if (error) {
    return (
      <div className="mt-6">
        <LoadError error={error} onRetry={() => refetch()} />
      </div>
    );
  }
  if (!data || data.workspaces === 0) return null; // nothing to count yet

  const numbers = [
    { label: "Workspaces", value: data.workspaces },
    { label: "Documents", value: data.documents },
    { label: "Ready to search", value: data.indexed },
  ];
  // These two are only interesting if they are not zero.
  if (data.waiting > 0) numbers.push({ label: "Being indexed", value: data.waiting });
  if (data.failed > 0) numbers.push({ label: "Failed", value: data.failed });
  return (
    <dl aria-label="Numbers" className="mt-6 flex flex-wrap gap-x-10 gap-y-4">
      {numbers.map(({ label, value }) => (
        <div key={label} className="flex flex-col-reverse">
          <dt className="text-sm text-muted">{label}</dt>
          <dd className="text-2xl font-semibold">{value.toLocaleString()}</dd>
        </div>
      ))}
    </dl>
  );
}

/** Conversations to continue, and what happened last. */
export function RecentWork() {
  const { data } = useDashboard(); // HomeNumbers shows the error
  if (!data || data.workspaces === 0) return null;
  return (
    <div className="mt-10 grid grid-cols-1 items-start gap-8 md:grid-cols-2">
      <section aria-labelledby="recent-conversations">
        <h2 id="recent-conversations" className="font-semibold">
          Recent conversations
        </h2>
        {data.recent_conversations.length === 0 && (
          <p className="mt-2 text-sm text-muted">Open a workspace and ask your first question.</p>
        )}
        <ul className="mt-2 divide-y divide-line">
          {data.recent_conversations.map((item) => (
            <RecentItem
              key={item.id}
              to={`/workspaces/${item.workspace_id}/chat/${item.id}`}
              text={item.title}
              details={`${item.workspace_name} · ${formatTime(item.updated_at)}`}
            />
          ))}
        </ul>
      </section>
      <section aria-labelledby="recent-activity">
        <h2 id="recent-activity" className="font-semibold">
          Recent activity
        </h2>
        {data.recent_activity.length === 0 && (
          <p className="mt-2 text-sm text-muted">Your uploads and searches will appear here.</p>
        )}
        <ul className="mt-2 divide-y divide-line">
          {data.recent_activity.map((item, index) => (
            <RecentItem
              key={index}
              to={linkOf(item)}
              text={item.text}
              details={[
                item.kind === "upload" ? "Uploaded" : "Searched",
                item.workspace_name,
                formatTime(item.created_at),
              ].join(" · ")}
            />
          ))}
        </ul>
      </section>
    </div>
  );
}

function linkOf({ workspace_id, document_id }: Activity): string {
  const workspace = `/workspaces/${workspace_id}`;
  return document_id ? `${workspace}/documents/${document_id}` : `${workspace}/search`;
}

function formatTime(time: string): string {
  return new Date(time).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}

function RecentItem({ to, text, details }: { to: string; text: string; details: string }) {
  return (
    <li className="py-2">
      <Link to={to} className="line-clamp-2 text-sm wrap-anywhere text-accent hover:underline">
        {text}
      </Link>
      <p className="mt-0.5 text-xs wrap-anywhere text-muted">{details}</p>
    </li>
  );
}
