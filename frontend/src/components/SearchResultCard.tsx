import { useState } from "react";
import { Link } from "react-router";

import { describePlace, linkToPiece } from "../services/places";
import type { SearchMethod, SearchResult } from "../types/api";

export type Positions = Record<SearchMethod, number | null>;

export const METHOD_NAMES: Record<SearchMethod, string> = {
  dense: "Meaning",
  keyword: "Keywords",
  hybrid: "Hybrid",
  reranked: "Reranked",
};

// Longer texts start folded.
const LONG_TEXT = 400;

interface Props {
  workspaceId: string;
  result: SearchResult;
  positions: Positions;
  methods: SearchMethod[]; // the ones to show
  sortedBy: SearchMethod;
}

export function SearchResultCard({ workspaceId, result, positions, methods, sortedBy }: Props) {
  const isLong = result.content.length > LONG_TEXT || result.content.split("\n").length > 6;
  const [isFolded, setIsFolded] = useState(isLong);

  return (
    <li className="rounded-lg border border-line bg-panel p-4">
      <Link
        to={linkToPiece(workspaceId, result.document_id, result.chunk_id)}
        className="font-mono text-sm font-medium wrap-anywhere text-accent hover:underline"
      >
        {result.file_name}
      </Link>{" "}
      <span className="text-sm text-muted">
        {[describePlace(result), result.symbol].filter(Boolean).join(" · ")}
      </span>
      <dl className="mt-2 flex flex-wrap gap-2 text-xs">
        {methods.map((method) => (
          <div
            key={method}
            className={`flex gap-1.5 rounded-full border px-2.5 py-0.5 ${
              method === sortedBy ? "border-accent text-accent" : "border-line text-muted"
            }`}
          >
            <dt>{METHOD_NAMES[method]}</dt>
            <dd className="font-mono font-semibold">
              {positions[method] === null ? "–" : `#${positions[method]}`}
            </dd>
          </div>
        ))}
      </dl>
      <pre
        className={`mt-3 font-mono text-xs wrap-anywhere whitespace-pre-wrap ${isFolded ? "line-clamp-6" : ""}`}
      >
        {result.content}
      </pre>
      {isLong && (
        <button
          type="button"
          aria-expanded={!isFolded}
          className="mt-2 text-sm font-medium text-accent hover:underline"
          onClick={() => setIsFolded(!isFolded)}
        >
          {isFolded ? "Show all" : "Show less"}
        </button>
      )}
    </li>
  );
}
