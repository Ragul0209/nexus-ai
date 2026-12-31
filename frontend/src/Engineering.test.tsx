import { screen, waitFor, within } from "@testing-library/react";
import { beforeEach, expect, test } from "vitest";

import { tokenStore } from "./services/api";
import { open, replies, requests, startFakeBackend } from "./test-backend";
import type {
  Citation,
  CodeExplanation,
  CodeSymbol,
  Diagnosis,
  SchemaAnalysis,
} from "./types/api";

const citation: Citation = {
  number: 1,
  file_name: "app/shop.py",
  page_number: null,
  start_line: 5,
  end_line: 6,
  symbol: "total",
  quote: "return sum(prices)",
  document_id: "d1",
  chunk_id: "c7",
};

const diagnosis: Diagnosis = {
  error_type: "TypeError",
  error_message: "unsupported operand",
  locations: [
    { file_name: "app/shop.py", line: 6, code: "sum(prices)", function: "total", symbol: null },
  ],
  diagnosed: true,
  explanation: "A price is <b>text</b>.",
  possible_causes: [
    { cause: "Prices are strings", supported: true, citations: [citation] },
    { cause: "The list is empty", supported: false, citations: [] },
  ],
  steps: ["Print the prices"],
  missing_information: ["The input"],
};

const symbol = (name: string, kind: CodeSymbol["kind"], start_line: number): CodeSymbol => ({
  name,
  kind,
  signature: "",
  docstring: null,
  start_line,
  end_line: start_line + 2,
});

const explanation: CodeExplanation = {
  file_name: "app/shop.py",
  symbol: symbol("total", "function", 5),
  start_line: 5,
  end_line: 7,
  code: "def total(prices):\n    result = sum(prices)\n    return result",
  used: [{ file_name: "app/tax.py", name: "add_tax", start_line: 1, end_line: 3 }],
  is_complete: true,
  summary: "It adds the prices.",
  steps: [
    { explanation: "Adds them", start_line: 6, end_line: 6 },
    { explanation: "Something else", start_line: null, end_line: null },
  ],
  result: "The total.",
};

const analysis: SchemaAnalysis = {
  tables: [
    {
      name: "orders",
      columns: [{ name: "user_id", type: "INT", nullable: true, default: null }],
      primary_key: [],
      unique_keys: [],
      foreign_keys: [{ columns: ["user_id"], table: "users", target_columns: ["id"] }],
      indexes: [],
      purpose: null,
    },
  ],
  relationships: [
    {
      kind: "many-to-one",
      from_table: "orders",
      from_columns: ["user_id"],
      to_table: "users",
      to_columns: ["id"],
      is_optional: true,
      through: null,
    },
  ],
  findings: [
    {
      severity: "problem",
      rule: "no_primary_key",
      table: "orders",
      columns: [],
      message: "The table has no primary key.",
    },
  ],
  ignored_count: 1,
  ignored: ["CREATE VIEW v"],
  summary: null,
  summary_is_complete: true,
  description_error: null,
};

const file = (id: string, file_name: string, file_type: string) => ({
  id,
  file_name,
  file_type,
  versions: [{ status: "indexed" }],
});

beforeEach(() => {
  tokenStore.set("good");
  startFakeBackend({
    "GET /workspaces/:id": () => [200, { id: "w1", name: "Shop" }],
    "GET /documents": () => [
      200,
      [file("d2", "b.py", "py"), file("d3", "plan.md", "md"), file("d1", "app/shop.py", "py")],
    ],
    "GET /documents/:id/symbols": ({ id }) => [
      200,
      id === "d1"
        ? [symbol("total", "function", 5), symbol("Cart.size", "method", 9), symbol("Cart.size", "method", 13)]
        : [],
    ],
    "POST /engineering/debug": () => [200, diagnosis],
    "POST /engineering/explain-code": () => [200, explanation],
    "POST /engineering/analyse-schema": ({ body }) => [
      200,
      body.describe
        ? {
            ...analysis,
            summary: "A small shop.",
            tables: [{ ...analysis.tables[0], purpose: "What people bought" }],
          }
        : analysis,
    ],
  });
});

const sent = (route: string) =>
  requests.filter((item) => item.route === route).map((item) => item.body);

test("an error shows facts and ideas apart", async () => {
  const user = open("/workspaces/w1/debug");
  const button = screen.queryByRole("button", { name: "Investigate" });
  expect(button).toBeDisabled();
  await user.type(screen.getByLabelText(/Error, traceback/), "TypeError: x");
  await user.click(button!);

  const facts = await screen.findByRole("region", { name: "The error" });
  expect(facts).toHaveTextContent("TypeError: unsupported operand");
  expect(facts).toHaveTextContent("app/shop.py line 6 · total");
  const ideas = screen.getByRole("region", { name: "Ideas" });
  expect(ideas).toHaveTextContent("It can be wrong");
  expect(ideas).toHaveTextContent("A price is <b>text</b>."); // never HTML
  expect(within(ideas).getByText("Prices are strings").closest("li")).toHaveTextContent(
    "Based on your files",
  );
  expect(within(ideas).getByText("The list is empty").closest("li")).toHaveTextContent("A guess");
  expect(within(ideas).getByRole("link", { name: "app/shop.py" })).toHaveAttribute(
    "href",
    "/workspaces/w1/documents/d1?piece=c7",
  );
  expect(sent("POST /engineering/debug")).toEqual([
    { workspace_id: "w1", problem: "TypeError: x" },
  ]);
});

test("an error that the documents do not know", async () => {
  replies["POST /engineering/debug"] = () => [
    200,
    { ...diagnosis, error_type: null, locations: [], diagnosed: false, explanation: "Nothing here." },
  ];
  const user = open("/workspaces/w1/debug");
  await user.type(screen.getByLabelText(/Error, traceback/), "x");
  await user.click(screen.getByRole("button", { name: "Investigate" }));
  expect(await screen.findByText("Nothing here.")).toBeInTheDocument();
  expect(screen.queryByRole("region", { name: "Ideas" })).not.toBeInTheDocument();
});

test("a failed investigation keeps the text", async () => {
  replies["POST /engineering/debug"] = () => [503, { detail: "The AI model is off" }];
  const user = open("/workspaces/w1/debug");
  await user.type(screen.getByLabelText(/Error, traceback/), "my error");
  await user.click(screen.getByRole("button", { name: "Investigate" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("The AI model is off");
  expect(screen.getByLabelText(/Error, traceback/)).toHaveValue("my error");
  expect(sent("POST /engineering/debug")).toHaveLength(1); // slow, so never repeated
});

test("explain a function and show the lines of a step", async () => {
  const user = open("/workspaces/w1/explain");
  const files = screen.getByLabelText("File");
  await waitFor(() => expect(files).toBeEnabled());
  // Only Python files, by name.
  expect(within(files).getAllByRole("option").map((item) => item.textContent)).toEqual([
    "Choose a file",
    "app/shop.py",
    "b.py",
  ]);
  await user.selectOptions(files, "app/shop.py");
  const names = screen.getByLabelText("Function, class or method");
  await waitFor(() => expect(names).toBeEnabled());
  // A property and its setter are one entry.
  expect(within(names).getAllByRole("option")).toHaveLength(3);
  await user.selectOptions(names, "total");
  await user.click(screen.getByRole("button", { name: "Explain" }));

  expect(await screen.findByText("It adds the prices.")).toBeInTheDocument();
  expect(sent("POST /engineering/explain-code")).toEqual([{ document_id: "d1", symbol: "total" }]);
  expect(screen.getByText("Something else").closest("li")!.querySelector("button")).toBeNull();
  await user.click(screen.getByRole("button", { name: "Show line 6" }));
  const code = screen.getByLabelText("Code of total");
  expect(code.querySelector("[aria-current]")).toHaveTextContent("6 result = sum(prices)");
});

test("the address can choose the file, and another file forgets the result", async () => {
  const user = open("/workspaces/w1/explain?document=d1");
  const names = screen.getByLabelText("Function, class or method");
  await waitFor(() => expect(names).toBeEnabled());
  await user.selectOptions(names, "total");
  await user.click(screen.getByRole("button", { name: "Explain" }));
  await screen.findByText("It adds the prices.");
  await user.selectOptions(screen.getByLabelText("File"), "b.py");
  expect(await screen.findByText("This file has none")).toBeInTheDocument();
  expect(screen.queryByText("It adds the prices.")).not.toBeInTheDocument();
});

test("a workspace without Python files", async () => {
  replies["GET /documents"] = () => [200, [file("d3", "plan.md", "md")]];
  open("/workspaces/w1/explain");
  expect(await screen.findByText(/no Python files/)).toBeInTheDocument();
});

test("a schema shows the facts first and is described on request", async () => {
  const user = open("/schema");
  await user.type(screen.getByLabelText("CREATE TABLE statements"), "create table orders");
  await user.selectOptions(screen.getByLabelText("Database"), "MySQL");
  await user.click(screen.getByRole("button", { name: "Analyse" }));
  const facts = await screen.findByRole("region", { name: "What the SQL contains" });
  expect(facts).toHaveTextContent("Problem orders");
  expect(facts).toHaveTextContent("orders (user_id) → users (id) many-to-one, optional");
  expect(facts).toHaveTextContent("1 other statement was not analysed");

  // The text changes, but the description is about what was analysed.
  await user.type(screen.getByLabelText("CREATE TABLE statements"), " changed");
  await user.click(screen.getByRole("button", { name: /Describe the tables/ }));
  expect(await screen.findByText("What people bought")).toBeInTheDocument();
  const input = { sql: "create table orders", dialect: "mysql" };
  expect(sent("POST /engineering/analyse-schema")).toEqual([
    { ...input, describe: false },
    { ...input, describe: true },
  ]);
});

test("the facts stay if the language model is off", async () => {
  const user = open("/schema");
  await user.type(screen.getByLabelText("CREATE TABLE statements"), "x");
  await user.click(screen.getByRole("button", { name: "Analyse" }));
  const describe = await screen.findByRole("button", { name: /Describe the tables/ });
  replies["POST /engineering/analyse-schema"] = () => [
    200,
    { ...analysis, description_error: "The AI model is off" },
  ];
  await user.click(describe);
  expect(await screen.findByRole("alert")).toHaveTextContent("The AI model is off");
  expect(screen.getByRole("region", { name: "What the SQL contains" })).toBeInTheDocument();
});
