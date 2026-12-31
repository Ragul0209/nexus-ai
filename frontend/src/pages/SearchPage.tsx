import { useState } from "react";
import { useLocation, useNavigate, useParams } from "react-router";

import { Button } from "../components/Button";
import { ErrorMessage } from "../components/ErrorMessage";
import { SearchHistory } from "../components/SearchHistory";
import {
  METHOD_NAMES,
  SearchResultCard,
  type Positions,
} from "../components/SearchResultCard";
import { TextField } from "../components/TextField";
import { useSearch, type SearchInput } from "../hooks/useSearch";
import type { SearchMethod, SearchResult } from "../types/api";

const CHOICES: { method: SearchMethod; label: string }[] = [
  { method: "reranked", label: "Compare all four methods" },
  { method: "hybrid", label: "Hybrid: meaning and keywords" },
  { method: "dense", label: "Meaning only" },
  { method: "keyword", label: "Keywords only" },
];

// Each method already contains the positions of the ones before it.
const SHOWN: Record<SearchMethod, SearchMethod[]> = {
  dense: ["dense"],
  keyword: ["keyword"],
  hybrid: ["dense", "keyword", "hybrid"],
  reranked: ["dense", "keyword", "hybrid", "reranked"],
};

export function SearchPage() {
  const workspaceId = useParams().workspaceId!;
  // The search is kept in the browser's history, but not in the address, because
  // addresses end up in logs. So "Back" returns to the search before.
  const input = (useLocation().state as { search?: SearchInput } | null)?.search ?? null;
  const navigate = useNavigate();
  const search = useSearch(workspaceId, input);

  function start(question: string, method: SearchMethod) {
    navigate(".", { state: { search: { question, method, id: Date.now() } } });
  }

  return (
    <div className="grid grid-cols-1 items-start gap-6 md:grid-cols-[minmax(0,1fr)_16rem]">
      <div className="space-y-6">
        {/* The key fills in the search that is shown. */}
        <SearchForm
          key={`form-${input?.id}`}
          input={input}
          isBusy={search.isFetching}
          onSearch={start}
        />
        {search.isFetching && <p className="text-muted">Searching…</p>}
        <ErrorMessage error={search.error} />
        {input && search.data && (
          <Results
            key={`results-${input.id}`}
            workspaceId={workspaceId}
            method={input.method}
            results={search.data}
          />
        )}
      </div>
      <SearchHistory
        workspaceId={workspaceId}
        onChoose={(item) => start(item.question, item.method)}
      />
    </div>
  );
}

interface FormProps {
  input: SearchInput | null;
  isBusy: boolean;
  onSearch: (question: string, method: SearchMethod) => void;
}

function SearchForm({ input, isBusy, onSearch }: FormProps) {
  const [question, setQuestion] = useState(input?.question ?? "");
  const [method, setMethod] = useState<SearchMethod>(input?.method ?? "reranked");
  return (
    <form
      className="space-y-4 rounded-lg border border-line bg-panel p-4"
      onSubmit={(event) => {
        event.preventDefault();
        onSearch(question.trim(), method);
      }}
    >
      <TextField
        label="Search for"
        placeholder="A question, a function name or an error message"
        required
        maxLength={1000}
        value={question}
        onChange={(event) => setQuestion(event.target.value)}
      />
      <div className="flex flex-wrap items-end gap-3">
        <label className="text-sm font-medium">
          Method
          <select
            className="mt-1 block rounded-md border border-muted bg-panel px-3 py-2 font-normal"
            value={method}
            onChange={(event) => setMethod(event.target.value as SearchMethod)}
          >
            {CHOICES.map((choice) => (
              <option key={choice.method} value={choice.method}>
                {choice.label}
              </option>
            ))}
          </select>
        </label>
        <Button type="submit" disabled={isBusy || !question.trim()}>
          Search
        </Button>
      </div>
    </form>
  );
}

interface ResultsProps {
  workspaceId: string;
  method: SearchMethod;
  results: SearchResult[]; // best first
}

function Results({ workspaceId, method, results }: ResultsProps) {
  const [sortedBy, setSortedBy] = useState(method);
  const methods = SHOWN[method];
  if (results.length === 0) {
    return (
      <p className="text-muted">
        Nothing was found. Documents that are still being indexed can only be found by their
        words.
      </p>
    );
  }
  const items = results.map((result, index) => {
    const positions: Positions = {
      dense: result.dense_rank,
      keyword: result.keyword_rank,
      hybrid: result.hybrid_rank,
      reranked: null,
    };
    positions[method] = index + 1;
    return { result, positions };
  });
  // Without a position it comes last.
  const place = (positions: Positions) => positions[sortedBy] ?? Infinity;
  items.sort((a, b) =>
    place(a.positions) === place(b.positions)
      ? a.positions[method]! - b.positions[method]!
      : place(a.positions) - place(b.positions),
  );

  return (
    <section aria-label="Results" className="space-y-3">
      <p className="text-sm text-muted">
        {results.length} {results.length === 1 ? "piece" : "pieces"} of text found.
        {methods.length > 1 && " The numbers are the position in each method’s own list."}
      </p>
      {methods.length > 1 && (
        <div role="group" aria-label="Order by" className="flex flex-wrap gap-2">
          {methods.map((name) => (
            <Button
              key={name}
              look={name === sortedBy ? "primary" : "plain"}
              aria-pressed={name === sortedBy}
              onClick={() => setSortedBy(name)}
            >
              {METHOD_NAMES[name]}
            </Button>
          ))}
        </div>
      )}
      <ol className="space-y-3">
        {items.map(({ result, positions }) => (
          <SearchResultCard
            key={result.chunk_id}
            workspaceId={workspaceId}
            result={result}
            positions={positions}
            methods={methods}
            sortedBy={sortedBy}
          />
        ))}
      </ol>
      {methods.length > 1 && (
        <p className="text-sm text-muted">
          “–” means that the piece is not among the first 20 of that method. Only the 20 best
          hybrid results are listed.
        </p>
      )}
    </section>
  );
}
