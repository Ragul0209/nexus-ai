import { useState } from "react";
import { useParams } from "react-router";

import { AnswerText } from "../components/AnswerText";
import { Button } from "../components/Button";
import { CitationList } from "../components/CitationList";
import { ErrorMessage } from "../components/ErrorMessage";
import { ResultSection } from "../components/ResultSection";
import { TextArea } from "../components/TextArea";
import { Waiting } from "../components/Waiting";
import { useInvestigate } from "../hooks/useEngineering";
import type { Diagnosis } from "../types/api";

export function DebugPage() {
  const workspaceId = useParams().workspaceId!;
  const [problem, setProblem] = useState("");
  const investigation = useInvestigate(workspaceId);

  return (
    <div className="space-y-6">
      <form
        className="space-y-4"
        onSubmit={(event) => {
          event.preventDefault();
          investigation.mutate(problem);
        }}
      >
        <TextArea
          label="Error, traceback or description"
          hint="Remove passwords and keys first. Nothing is executed or saved, so stay on this page until the result is there."
          rows={9}
          maxLength={20_000}
          value={problem}
          onChange={(event) => setProblem(event.target.value)}
        />
        <Button type="submit" disabled={investigation.isPending || !problem.trim()}>
          Investigate
        </Button>
      </form>
      <ErrorMessage error={investigation.error} />
      {investigation.isPending && (
        <Waiting text="Reading the error and looking for related code." />
      )}
      {investigation.data && (
        <DiagnosisView workspaceId={workspaceId} diagnosis={investigation.data} />
      )}
    </div>
  );
}

function DiagnosisView({
  workspaceId,
  diagnosis,
}: {
  workspaceId: string;
  diagnosis: Diagnosis;
}) {
  const { error_type, error_message, locations } = diagnosis;
  return (
    <div className="space-y-6">
      {(error_type || locations.length > 0) && (
        <ResultSection title="The error" origin="facts">
          {error_type && (
            <p className="font-mono text-sm wrap-anywhere">
              <strong>{error_type}</strong>
              {error_message && `: ${error_message}`}
            </p>
          )}
          {locations.length > 0 ? (
            <div>
              <h3 className="text-sm font-medium">Places in your files, closest first</h3>
              <ol className="mt-2 space-y-3 text-sm">
                {locations.map((place, index) => (
                  <li key={index}>
                    <span className="font-mono wrap-anywhere">{place.file_name}</span>{" "}
                    <span className="text-muted">
                      {[`line ${place.line}`, place.symbol ?? place.function]
                        .filter(Boolean)
                        .join(" · ")}
                    </span>
                    <pre className="mt-1 border-l-2 border-line pl-3 font-mono text-xs wrap-anywhere whitespace-pre-wrap text-muted">
                      {place.code}
                    </pre>
                  </li>
                ))}
              </ol>
            </div>
          ) : (
            <p className="text-sm text-muted">
              No code line of this error was found in the uploaded files. Perhaps the file is
              missing here, or was changed since.
            </p>
          )}
        </ResultSection>
      )}

      {diagnosis.diagnosed ? (
        <ResultSection title="Ideas" origin="model">
          <AnswerText text={diagnosis.explanation} />
          {diagnosis.possible_causes.length > 0 && (
            <div>
              <h3 className="font-medium">Possible causes</h3>
              <ol className="mt-2 space-y-4">
                {diagnosis.possible_causes.map((item, index) => (
                  <li key={index} className="rounded-md border border-line p-3">
                    <p className="mb-1 text-sm font-medium">
                      {item.supported ? (
                        <span className="text-accent">Based on your files</span>
                      ) : (
                        <span className="text-danger">A guess, nothing in your files shows it</span>
                      )}
                    </p>
                    <AnswerText text={item.cause} />
                    <CitationList workspaceId={workspaceId} citations={item.citations} />
                  </li>
                ))}
              </ol>
            </div>
          )}
          <TextList title="What to check" items={diagnosis.steps} />
          <TextList title="What is still missing" items={diagnosis.missing_information} />
        </ResultSection>
      ) : (
        <p role="status" className="rounded-lg border border-dashed border-line p-6 text-muted">
          {diagnosis.explanation || "The documents of this workspace say nothing about this error."}
        </p>
      )}
    </div>
  );
}

function TextList({ title, items }: { title: string; items: string[] }) {
  if (items.length === 0) return null;
  return (
    <div>
      <h3 className="font-medium">{title}</h3>
      <ol className="mt-2 list-decimal space-y-1 pl-6">
        {items.map((item, index) => (
          <li key={index}>
            <AnswerText text={item} />
          </li>
        ))}
      </ol>
    </div>
  );
}
