import { useState } from "react";

import { AnswerText } from "../components/AnswerText";
import { LoadError } from "../components/LoadError";
import { METHOD_NAMES } from "../components/SearchResultCard";
import { SelectField } from "../components/SelectField";
import { useBenchmarkResults } from "../hooks/useEvaluation";
import type { AnswerReport, QuestionKind, RetrievalReport, Scores } from "../types/api";

type Metric = Exclude<keyof Scores, "questions">;

const METRICS: Record<Metric, { name: string; meaning: string }> = {
  recall_at_5: {
    name: "Recall@5",
    meaning: "How much of the correct text is among the first 5 results.",
  },
  precision_at_5: {
    name: "Precision@5",
    meaning:
      "How many of the first 5 results are correct. Most questions have only one or two correct pieces, so 1.00 is out of reach.",
  },
  mrr_at_10: {
    name: "MRR@10",
    meaning: "How early the first correct result comes. 1.00 is always first, 0.50 is second.",
  },
  ndcg_at_10: {
    name: "NDCG@10",
    meaning: "How close the first 10 results are to the perfect order.",
  },
  first_is_correct: {
    name: "First is correct",
    meaning: "How often the very first result is correct.",
  },
  found_in_top_5: {
    name: "Found in top 5",
    meaning: "How often at least one of the first 5 results is correct.",
  },
  found_in_chat_text: {
    name: "Found for chat",
    meaning: "How often a correct result is in the text that the chat gives to the model.",
  },
  median_ms: { name: "Time", meaning: "The usual time of one search. Shorter is better." },
};
const METRIC_KEYS = Object.keys(METRICS) as Metric[];

const KINDS: Record<QuestionKind, string> = {
  conceptual: "Ideas and reasons",
  keyword: "Exact words",
  api: "API",
  code: "Code",
};

function format(metric: Metric, value: number): string {
  if (metric !== "median_ms") return value.toFixed(2);
  return `${value.toLocaleString(undefined, { maximumFractionDigits: 0 })} ms`;
}

function formatDate(time: string): string {
  return new Date(time).toLocaleDateString(undefined, { dateStyle: "medium" });
}

export function BenchmarkPage() {
  const { data, error, isPending, refetch } = useBenchmarkResults();
  return (
    <>
      <h1 className="text-2xl font-semibold">Benchmark</h1>
      <p className="mt-1 max-w-prose text-muted">
        How well search and answers work, measured with fixed questions about the NEXUS AI
        project itself. Your own documents are not part of it.
      </p>
      <div className="mt-8 space-y-12">
        {isPending && <p className="text-muted">Loading…</p>}
        <LoadError error={error} onRetry={() => refetch()} />
        {data && (
          <>
            {data.retrieval ? <SearchScores report={data.retrieval} /> : <NeverRun what="search" />}
            {data.answers ? <AnswerScores report={data.answers} /> : <NeverRun what="answer" />}
          </>
        )}
      </div>
    </>
  );
}

function NeverRun({ what }: { what: string }) {
  return (
    <p className="rounded-lg border border-dashed border-line p-6 text-muted">
      The {what} benchmark was never run. The README explains how to start it.
    </p>
  );
}

function SearchScores({ report }: { report: RetrievalReport }) {
  const [metric, setMetric] = useState<Metric>("recall_at_5");
  const [kind, setKind] = useState<QuestionKind | "">("");
  const rows = report.methods.flatMap(({ method, overall, by_kind }) => {
    const scores = kind ? by_kind[kind] : overall;
    return scores ? [{ method, scores }] : [];
  });
  // Scores are drawn on a scale from 0 to 1, so a small lead looks small.
  const full =
    metric === "median_ms" ? Math.max(...rows.map((row) => row.scores.median_ms), 1) : 1;

  return (
    <section aria-labelledby="search-scores" className="space-y-6">
      <div>
        <h2 id="search-scores" className="text-lg font-semibold">
          Search methods
        </h2>
        <p className="text-sm text-muted">
          {formatDate(report.created_at)} · {report.documents} documents, {report.chunks} pieces ·
          code version {report.commit.slice(0, 7)}
        </p>
      </div>
      <div className="grid gap-4 sm:max-w-lg sm:grid-cols-2">
        <SelectField
          label="Score"
          value={metric}
          onChange={(event) => setMetric(event.target.value as Metric)}
        >
          {METRIC_KEYS.map((key) => (
            <option key={key} value={key}>
              {METRICS[key].name}
            </option>
          ))}
        </SelectField>
        <SelectField
          label="Questions"
          value={kind}
          onChange={(event) => setKind(event.target.value as QuestionKind | "")}
        >
          <option value="">All questions</option>
          {Object.entries(KINDS).map(([key, name]) => (
            <option key={key} value={key}>
              {name}
            </option>
          ))}
        </SelectField>
      </div>
      <figure className="rounded-lg border border-line bg-panel p-4">
        <figcaption className="text-sm">
          <strong className="font-semibold">{METRICS[metric].name}</strong>, average of{" "}
          {rows[0]?.scores.questions ?? 0} questions.{" "}
          <span className="text-muted">{METRICS[metric].meaning}</span>
        </figcaption>
        <ul aria-label="Chart" className="mt-4 space-y-3">
          {rows.map(({ method, scores }) => (
            <li
              key={method}
              className="grid grid-cols-[5.5rem_minmax(0,1fr)] items-center gap-3 text-sm"
            >
              <span>{METHOD_NAMES[method]}</span>
              {/* The number needs room behind the longest bar. */}
              <span className="flex items-center gap-2 border-l border-line pr-20">
                <span
                  className="h-5 shrink-0 rounded-r bg-accent"
                  style={{ width: `${(scores[metric] / full) * 100}%` }}
                />
                <span className="whitespace-nowrap tabular-nums">
                  {format(metric, scores[metric])}
                </span>
              </span>
            </li>
          ))}
        </ul>
      </figure>
      <div className="overflow-x-auto">
        <table aria-label="All scores" className="w-full text-sm max-sm:text-xs">
          <thead className="text-muted">
            <tr className="border-b border-line">
              <th className="py-2 pr-2 text-left font-normal sm:pr-4">Score</th>
              {rows.map(({ method }) => (
                <th key={method} className="px-1 py-2 text-right sm:px-2 font-normal">
                  {METHOD_NAMES[method]}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {METRIC_KEYS.map((key) => (
              <tr key={key} className="border-b border-line">
                <th className="py-2 pr-2 text-left font-normal sm:pr-4">{METRICS[key].name}</th>
                {rows.map(({ method, scores }) => (
                  <td key={method} className="px-1 py-2 text-right sm:px-2 whitespace-nowrap tabular-nums">
                    {format(key, scores[key])}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <details>
        <summary className="cursor-pointer text-sm font-medium">
          Every question: position of the first correct result
        </summary>
        <div className="mt-3 overflow-x-auto">
          <table aria-label="Every question" className="w-full text-sm">
            <thead className="text-muted">
              <tr className="border-b border-line">
                <th className="py-2 pr-2 text-left font-normal sm:pr-4">Question</th>
                {report.methods.map(({ method }) => (
                  <th key={method} className="px-1 py-2 text-right sm:px-2 font-normal">
                    {METHOD_NAMES[method]}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {report.questions.map((item) => (
                <tr key={item.id} className="border-b border-line align-top">
                  <td className="min-w-48 py-2 pr-4">{item.question}</td>
                  {report.methods.map(({ method }) => (
                    <td key={method} className="px-1 py-2 text-right sm:px-2 tabular-nums">
                      {item.ranks[method]?.[0] ?? "–"}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
          <p className="mt-2 text-sm text-muted">“–” means that it is not in the first 10.</p>
        </div>
      </details>
    </section>
  );
}

function AnswerScores({ report }: { report: AnswerReport }) {
  const { summary } = report;
  const numbers = [
    { label: "Questions answered", value: `${summary.answered} of ${summary.answerable}` },
    {
      label: "Answers with the key facts",
      value: `${summary.with_key_facts} of ${summary.answered}`,
    },
    {
      label: "Sources that hold the proof",
      value: `${summary.correct_citations} of ${summary.citations}`,
    },
    {
      label: "Refused without evidence",
      value: `${summary.correctly_refused} of ${summary.unanswerable}`,
    },
    { label: "Usual time", value: `${Math.round(summary.median_seconds)} s` },
  ];
  return (
    <section aria-labelledby="answer-scores" className="space-y-6">
      <div>
        <h2 id="answer-scores" className="text-lg font-semibold">
          Answers
        </h2>
        <p className="text-sm text-muted">
          {formatDate(report.created_at)} · {report.model} · {report.answers.length} questions, too
          few for exact percentages
        </p>
      </div>
      <dl aria-label="Answer results" className="flex flex-wrap gap-x-10 gap-y-4">
        {numbers.map(({ label, value }) => (
          <div key={label} className="flex flex-col-reverse">
            <dt className="text-sm text-muted">{label}</dt>
            <dd className="text-2xl font-semibold">{value}</dd>
          </div>
        ))}
      </dl>
      <details>
        <summary className="cursor-pointer text-sm font-medium">Every answer</summary>
        <ol className="mt-3 divide-y divide-line">
          {report.answers.map((item) => (
            <li key={item.id} className="space-y-1 py-3 text-sm">
              <h3 className="font-medium">{item.question}</h3>
              <AnswerText text={item.answer} />
              <p className="text-muted">Expected: {item.expected_answer}</p>
              <p className="text-muted">
                {[
                  !item.answered &&
                    (item.kind === "no_answer" ? "refused, which is correct" : "not answered"),
                  item.answered && item.has_key_facts === true && "has the key facts",
                  item.answered && item.has_key_facts === false && "key facts are missing",
                  item.citations > 0 &&
                    `${item.correct_citations} of ${item.citations} sources hold the proof`,
                  `${Math.round(item.seconds)} s`,
                ]
                  .filter(Boolean)
                  .join(" · ")}
              </p>
            </li>
          ))}
        </ol>
      </details>
    </section>
  );
}
