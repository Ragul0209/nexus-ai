import { useClearSearches, useSearchHistory } from "../hooks/useSearch";
import type { SearchHistoryItem } from "../types/api";
import { Button } from "./Button";
import { ErrorMessage } from "./ErrorMessage";
import { METHOD_NAMES } from "./SearchResultCard";

interface Props {
  workspaceId: string;
  onChoose: (item: SearchHistoryItem) => void;
}

export function SearchHistory({ workspaceId, onChoose }: Props) {
  const history = useSearchHistory(workspaceId);
  const clear = useClearSearches(workspaceId);
  const items = history.data ?? [];

  return (
    <aside aria-label="Recent searches" className="space-y-3">
      <h2 className="font-semibold">Recent searches</h2>
      <ErrorMessage error={history.error ?? clear.error} />
      {history.data?.length === 0 && (
        <p className="text-sm text-muted">Your searches will appear here.</p>
      )}
      <ul className="space-y-1">
        {items.map((item) => (
          <li key={item.id}>
            <button
              type="button"
              className="w-full rounded-md px-3 py-2 text-left text-sm hover:bg-panel"
              onClick={() => onChoose(item)}
            >
              <span className="block truncate">{item.question}</span>
              <span className="text-xs text-muted">
                {METHOD_NAMES[item.method]} · {item.result_count} found ·{" "}
                {Math.round(item.latency_ms)} ms
              </span>
            </button>
          </li>
        ))}
      </ul>
      {items.length > 0 && (
        <Button look="plain" disabled={clear.isPending} onClick={() => clear.mutate()}>
          Clear all
        </Button>
      )}
    </aside>
  );
}
