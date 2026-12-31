import { useState } from "react";
import { useParams, useSearchParams } from "react-router";

import { AnswerText } from "../components/AnswerText";
import { Button } from "../components/Button";
import { ErrorMessage } from "../components/ErrorMessage";
import { LoadError } from "../components/LoadError";
import { ResultSection } from "../components/ResultSection";
import { SelectField } from "../components/SelectField";
import { Waiting } from "../components/Waiting";
import { useDocuments } from "../hooks/useDocuments";
import { useExplainCode, useSymbols } from "../hooks/useEngineering";
import { describePlace } from "../services/places";
import type { CodeExplanation } from "../types/api";

export function ExplainPage() {
  const workspaceId = useParams().workspaceId!;
  // The file is in the address, so that a document page can link to it.
  const [params, setParams] = useSearchParams();
  const documentId = params.get("document") ?? "";
  const [symbol, setSymbol] = useState("");
  const documents = useDocuments(workspaceId);
  const symbols = useSymbols(documentId);
  const explanation = useExplainCode();

  const files = documents.data
    ?.filter((document) => document.file_type === "py")
    .sort((a, b) => a.file_name.localeCompare(b.file_name));

  if (documents.error) {
    return <LoadError error={documents.error} onRetry={() => documents.refetch()} />;
  }
  if (files?.length === 0) {
    return (
      <p className="rounded-lg border border-dashed border-line p-6 text-muted">
        This workspace has no Python files. Add some on the Documents tab to have them
        explained.
      </p>
    );
  }
  // Property and setter share one name, and are explained together.
  const names = [...new Map(symbols.data?.map((item) => [item.name, item])).values()];
  return (
    <div className="space-y-6">
      <form
        className="grid items-end gap-4 sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto]"
        onSubmit={(event) => {
          event.preventDefault();
          explanation.mutate({ documentId, symbol });
        }}
      >
        <SelectField
          label="File"
          value={documentId}
          disabled={!files || explanation.isPending}
          onChange={(event) => {
            setSymbol("");
            explanation.reset();
            setParams({ document: event.target.value }, { replace: true });
          }}
        >
          <option value="" disabled>
            Choose a file
          </option>
          {files?.map((file) => (
            <option key={file.id} value={file.id}>
              {file.file_name}
            </option>
          ))}
        </SelectField>
        <SelectField
          label="Function, class or method"
          value={symbol}
          disabled={names.length === 0 || explanation.isPending}
          onChange={(event) => setSymbol(event.target.value)}
        >
          <option value="" disabled>
            {symbols.data?.length === 0 ? "This file has none" : "Choose one"}
          </option>
          {names.map((item) => (
            <option key={item.name} value={item.name}>
              {item.name} ({item.kind})
            </option>
          ))}
        </SelectField>
        <Button type="submit" disabled={!symbol || explanation.isPending}>
          Explain
        </Button>
      </form>
      <LoadError error={symbols.error} onRetry={() => symbols.refetch()} />
      <ErrorMessage error={explanation.error} />
      {explanation.isPending && <Waiting text="Reading the code and what it uses." />}
      {explanation.data && (
        // The key forgets the marked lines of the explanation before.
        <ExplanationView key={explanation.submittedAt} explanation={explanation.data} />
      )}
    </div>
  );
}

interface Lines {
  start: number;
  end: number;
}

function ExplanationView({ explanation }: { explanation: CodeExplanation }) {
  const [marked, setMarked] = useState<Lines | null>(null);
  const { symbol, start_line, used } = explanation;
  return (
    <div className="grid grid-cols-1 items-start gap-6 lg:grid-cols-2">
      <div className="lg:sticky lg:top-4">
        <ResultSection title="Code" origin="facts">
          <p className="text-sm text-muted">
            <span className="font-mono wrap-anywhere">{explanation.file_name}</span>{" "}
            {describePlace({ page_number: null, start_line, end_line: explanation.end_line })}
          </p>
          <pre
            aria-label={`Code of ${symbol.name}`}
            className="max-h-[60dvh] overflow-auto font-mono text-xs leading-5"
          >
            {explanation.code.split("\n").map((line, index) => {
              const number = start_line + index;
              const isMarked =
                marked !== null && number >= marked.start && number <= marked.end;
              return (
                <div
                  key={number}
                  aria-current={isMarked || undefined}
                  // Only the first marked line, and only if it is out of sight.
                  ref={
                    isMarked && number === marked.start
                      ? (element) => element?.scrollIntoView?.({ block: "nearest" })
                      : undefined
                  }
                  className={`flex w-max min-w-full gap-3 border-l-2 ${
                    isMarked ? "border-accent bg-page" : "border-transparent"
                  }`}
                >
                  <span className="w-9 shrink-0 text-right text-muted select-none">{number}</span>
                  <code>{line || " "}</code>
                </div>
              );
            })}
          </pre>
          {used.length > 0 && (
            <div className="text-sm">
              <h3 className="font-medium">Other code that was read</h3>
              <ul className="mt-1 space-y-1 text-muted">
                {used.map((part) => (
                  <li key={`${part.file_name} ${part.start_line}`} className="wrap-anywhere">
                    <span className="font-mono text-ink">{part.name}</span> in {part.file_name},{" "}
                    {describePlace({ page_number: null, ...part })}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </ResultSection>
      </div>
      <ResultSection title="Explanation" origin="model">
        {!explanation.is_complete && (
          <p className="text-sm text-danger">
            This code is very long, so its end was not read and is not explained.
          </p>
        )}
        <AnswerText text={explanation.summary} />
        {explanation.steps.length > 0 && (
          <div>
            <h3 className="font-medium">Step by step</h3>
            <ol className="mt-2 list-decimal space-y-3 pl-6">
              {explanation.steps.map((step, index) => (
                <li key={index}>
                  <AnswerText text={step.explanation} />
                  {step.start_line !== null && (
                    <button
                      type="button"
                      className="text-sm font-medium text-accent hover:underline"
                      onClick={() =>
                        setMarked({ start: step.start_line!, end: step.end_line! })
                      }
                    >
                      Show {describePlace({ page_number: null, ...step })}
                    </button>
                  )}
                </li>
              ))}
            </ol>
          </div>
        )}
        {explanation.result && (
          <div>
            <h3 className="font-medium">Result</h3>
            <AnswerText text={explanation.result} />
          </div>
        )}
      </ResultSection>
    </div>
  );
}
