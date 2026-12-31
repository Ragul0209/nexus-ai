import { useState } from "react";

import { AnswerText } from "../components/AnswerText";
import { Button } from "../components/Button";
import { ErrorMessage } from "../components/ErrorMessage";
import { ResultSection } from "../components/ResultSection";
import { SelectField } from "../components/SelectField";
import { TextArea } from "../components/TextArea";
import { Waiting } from "../components/Waiting";
import { useAnalyseSchema } from "../hooks/useEngineering";
import type {
  SchemaAnalysis,
  SchemaRelationship,
  SchemaTable,
  SqlDialect,
} from "../types/api";

const DIALECTS: Record<SqlDialect, string> = {
  postgres: "PostgreSQL",
  mysql: "MySQL",
  sqlite: "SQLite",
};

export function SchemaPage() {
  const [sql, setSql] = useState("");
  const [dialect, setDialect] = useState<SqlDialect>("postgres");
  const facts = useAnalyseSchema(); // takes a moment
  const description = useAnalyseSchema(); // asks the language model

  return (
    <>
      <h1 className="text-2xl font-semibold">Analyse a database schema</h1>
      <p className="mt-1 text-muted">
        Finds the tables, how they belong together, and possible problems.
      </p>
      <form
        className="mt-6 space-y-4"
        onSubmit={(event) => {
          event.preventDefault();
          description.reset();
          facts.mutate({ sql, dialect, describe: false });
        }}
      >
        <TextArea
          label="CREATE TABLE statements"
          hint="For example from “pg_dump --schema-only”. The SQL is only read, never executed or saved."
          rows={10}
          maxLength={200_000}
          value={sql}
          onChange={(event) => setSql(event.target.value)}
        />
        <div className="flex flex-wrap items-end gap-3">
          <SelectField
            label="Database"
            value={dialect}
            onChange={(event) => setDialect(event.target.value as SqlDialect)}
          >
            {Object.entries(DIALECTS).map(([value, name]) => (
              <option key={value} value={value}>
                {name}
              </option>
            ))}
          </SelectField>
          <Button
            type="submit"
            disabled={!sql.trim() || facts.isPending || description.isPending}
          >
            Analyse
          </Button>
        </div>
      </form>
      <div className="mt-6 space-y-6">
        <ErrorMessage error={facts.error} />
        {facts.data && (
          <>
            <Facts analysis={facts.data} />
            {description.data ? (
              <Description analysis={description.data} />
            ) : description.isPending ? (
              <Waiting text="Describing the tables." />
            ) : (
              <Button
                look="plain"
                // The SQL that was analysed, even if the text has changed since.
                onClick={() => description.mutate({ ...facts.variables, describe: true })}
              >
                Describe the tables with the language model
              </Button>
            )}
            <ErrorMessage error={description.error} />
          </>
        )}
      </div>
    </>
  );
}

function Facts({ analysis }: { analysis: SchemaAnalysis }) {
  const { tables, relationships, findings, ignored, ignored_count } = analysis;
  return (
    <ResultSection title="What the SQL contains" origin="facts">
      <div>
        <h3 className="font-medium">Possible problems</h3>
        {findings.length === 0 && (
          <p className="text-sm text-muted">Our rules found nothing.</p>
        )}
        <ul className="mt-2 space-y-2 text-sm">
          {findings.map((item, index) => (
            <li key={index}>
              <span
                className={`font-medium ${item.severity === "problem" ? "text-danger" : "text-muted"}`}
              >
                {item.severity === "problem" ? "Problem" : "Worth a look"}
              </span>{" "}
              <span className="font-mono wrap-anywhere">
                {item.table}
                {item.columns.length > 0 && ` (${item.columns.join(", ")})`}
              </span>
              <p className="wrap-anywhere">{item.message}</p>
            </li>
          ))}
        </ul>
      </div>
      <div>
        <h3 className="font-medium">Relationships</h3>
        {relationships.length === 0 && (
          <p className="text-sm text-muted">No foreign keys were found.</p>
        )}
        <ul className="mt-2 space-y-1 text-sm">
          {relationships.map((item, index) => (
            <li key={index} className="wrap-anywhere">
              {describeRelationship(item)}
            </li>
          ))}
        </ul>
      </div>
      <div>
        <h3 className="font-medium">Tables ({tables.length})</h3>
        <ul className="mt-2 divide-y divide-line">
          {tables.map((table) => (
            <li key={table.name}>
              <TableDetails table={table} />
            </li>
          ))}
        </ul>
      </div>
      {ignored_count > 0 && (
        <details className="text-sm text-muted">
          <summary className="cursor-pointer">
            {ignored_count} other {ignored_count === 1 ? "statement was" : "statements were"} not
            analysed
          </summary>
          <ul className="mt-2 space-y-1 font-mono text-xs wrap-anywhere">
            {ignored.map((text, index) => (
              <li key={index}>{text}</li>
            ))}
          </ul>
        </details>
      )}
    </ResultSection>
  );
}

function describeRelationship(item: SchemaRelationship) {
  const from = `${item.from_table} (${item.from_columns.join(", ")})`;
  const to = `${item.to_table} (${item.to_columns.join(", ")})`;
  const notes = [
    item.kind,
    item.through && `through ${item.through}`,
    // Many-to-many always allows none.
    item.is_optional && item.kind !== "many-to-many" && "optional",
  ];
  return (
    <>
      <span className="font-mono">
        {from} → {to}
      </span>{" "}
      <span className="text-muted">{notes.filter(Boolean).join(", ")}</span>
    </>
  );
}

function TableDetails({ table }: { table: SchemaTable }) {
  const targets = new Map(
    table.foreign_keys.flatMap((key) => key.columns.map((name) => [name, key.table])),
  );
  return (
    <details className="py-2 text-sm">
      <summary className="cursor-pointer wrap-anywhere">
        <span className="font-mono font-medium">{table.name}</span>{" "}
        <span className="text-muted">
          {table.columns.length} {table.columns.length === 1 ? "column" : "columns"}
        </span>
      </summary>
      <div className="mt-2 overflow-x-auto">
        <table className="w-full text-left">
          <thead className="text-muted">
            <tr>
              <th className="pr-4 font-normal">Column</th>
              <th className="pr-4 font-normal">Type</th>
              <th className="font-normal">Notes</th>
            </tr>
          </thead>
          <tbody>
            {table.columns.map((column) => (
              <tr key={column.name} className="align-top">
                <td className="py-0.5 pr-4 font-mono">{column.name}</td>
                <td className="py-0.5 pr-4 font-mono">{column.type}</td>
                <td className="py-0.5 text-muted">
                  {[
                    table.primary_key.includes(column.name) && "primary key",
                    targets.has(column.name) && `refers to ${targets.get(column.name)}`,
                    column.nullable && "can be empty",
                    column.default !== null && `default ${column.default}`,
                  ]
                    .filter(Boolean)
                    .join(", ")}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <ul className="mt-2 text-muted">
        {table.unique_keys.map((columns) => (
          <li key={columns.join()}>Unique: {columns.join(", ")}</li>
        ))}
        {table.indexes.map((index, position) => (
          <li key={position}>
            Index: {index.name ?? "without a name"} ({index.columns.join(", ")}
            {!index.is_complete && ", with an expression or condition"})
          </li>
        ))}
      </ul>
    </details>
  );
}

function Description({ analysis }: { analysis: SchemaAnalysis }) {
  if (analysis.description_error) {
    return (
      <p role="alert" className="rounded-md bg-danger-soft px-3 py-2 text-sm text-danger">
        {analysis.description_error}
      </p>
    );
  }
  return (
    <ResultSection title="What the tables are probably for" origin="model">
      {!analysis.summary_is_complete && (
        <p className="text-sm text-danger">
          There are too many tables, so only the first ones were read.
        </p>
      )}
      {analysis.summary && <AnswerText text={analysis.summary} />}
      <dl className="space-y-2 text-sm">
        {analysis.tables
          .filter((table) => table.purpose)
          .map((table) => (
            <div key={table.name}>
              <dt className="font-mono font-medium wrap-anywhere">{table.name}</dt>
              <dd>
                <AnswerText text={table.purpose!} />
              </dd>
            </div>
          ))}
      </dl>
    </ResultSection>
  );
}
