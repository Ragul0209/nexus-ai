import { screen, waitFor, within } from "@testing-library/react";
import { beforeEach, expect, test } from "vitest";

import { tokenStore } from "./services/api";
import { open, replies, requests, startFakeBackend } from "./test-backend";
import type { Chunk, SearchHistoryItem, SearchResult } from "./types/api";

let history: SearchHistoryItem[];

function result(
  name: string,
  dense: number | null,
  keyword: number | null,
  hybrid: number | null,
): SearchResult {
  return {
    score: 1,
    dense_rank: dense,
    keyword_rank: keyword,
    hybrid_rank: hybrid,
    file_name: name,
    page_number: 3,
    start_line: null,
    end_line: null,
    symbol: null,
    content: `Text of ${name}`,
    chunk_id: `c-${name}`,
    document_id: `d-${name}`,
  };
}

beforeEach(() => {
  tokenStore.set("good");
  history = [];
  startFakeBackend({
    "GET /workspaces/:id": () => [200, { id: "w1", name: "Shop" }],
    "GET /search/history": () => [200, history],
    "DELETE /search/history": () => {
      history = [];
      return [204];
    },
    "POST /search": ({ body }) => {
      history = [
        {
          id: `h${history.length}`,
          question: body.question,
          method: body.method,
          result_count: 3,
          latency_ms: 12.6,
          created_at: "2026-12-31T10:00:00Z",
        },
        ...history,
      ];
      const results = [result("a", 2, null, 3), result("b", 1, 2, 1), result("c", null, 1, 2)];
      return [200, { results }];
    },
  });
});

const searches = () => requests.filter((item) => item.route === "POST /search");

async function namesInOrder() {
  const results = await screen.findByRole("region", { name: "Results" });
  return within(results)
    .getAllByRole("link")
    .map((link) => link.textContent);
}

test("one search compares all four methods", async () => {
  const user = open("/workspaces/w1/search");
  await user.type(screen.getByLabelText("Search for"), "token");
  await user.click(screen.getByRole("button", { name: "Search" }));
  expect(await namesInOrder()).toEqual(["a", "b", "c"]);
  expect(searches().map((item) => item.body)).toEqual([
    { workspace_id: "w1", question: "token", method: "reranked", limit: 20 },
  ]);
  expect(screen.getByText("Text of a").closest("li")).toHaveTextContent(
    "Meaning#2Keywords–Hybrid#3Reranked#1",
  );

  await user.click(screen.getByRole("button", { name: "Meaning" }));
  expect(await namesInOrder()).toEqual(["b", "a", "c"]);
  await user.click(screen.getByRole("button", { name: "Keywords" }));
  expect(await namesInOrder()).toEqual(["c", "b", "a"]);
  expect(searches()).toHaveLength(1); // sorting needs no new search
});

test("a single method shows only its own positions", async () => {
  const user = open("/workspaces/w1/search");
  await user.type(screen.getByLabelText("Search for"), "token");
  await user.selectOptions(screen.getByLabelText("Method"), "Keywords only");
  await user.click(screen.getByRole("button", { name: "Search" }));
  await namesInOrder();
  expect(screen.getByText("Text of a").closest("li")).toHaveTextContent("Keywords#1");
  expect(screen.queryByRole("group", { name: "Order by" })).not.toBeInTheDocument();
});

test("recent searches can be repeated and cleared", async () => {
  const user = open("/workspaces/w1/search");
  await user.type(screen.getByLabelText("Search for"), "token");
  await user.click(screen.getByRole("button", { name: "Search" }));
  const recent = screen.getByRole("complementary", { name: "Recent searches" });
  await user.click(await within(recent).findByRole("button", { name: /token/ }));
  await waitFor(() => expect(searches()).toHaveLength(2));
  expect(screen.getByLabelText("Search for")).toHaveValue("token");
  expect(recent).toHaveTextContent("3 found · 13 ms");

  await user.click(within(recent).getByRole("button", { name: "Clear all" }));
  expect(await within(recent).findByText(/will appear here/)).toBeInTheDocument();
});

test("nothing found, and a search that fails", async () => {
  replies["POST /search"] = () => [200, { results: [] }];
  const user = open("/workspaces/w1/search");
  await user.type(screen.getByLabelText("Search for"), "token{Enter}");
  expect(await screen.findByText(/Nothing was found/)).toBeInTheDocument();

  replies["POST /search"] = () => [503, { detail: "Search is unavailable right now" }];
  await user.type(screen.getByLabelText("Search for"), "s{Enter}");
  expect(await screen.findByRole("alert")).toHaveTextContent("Search is unavailable");
  expect(screen.queryByText(/Nothing was found/)).not.toBeInTheDocument();
});

const chunks: Chunk[] = Array.from({ length: 120 }, (_, n) => ({
  id: `p${n}`,
  chunk_index: n,
  page_number: null,
  start_line: null,
  end_line: null,
  symbol: null,
  token_count: 1,
  content: `text ${n}`,
}));

test.each([
  ["p110", 120], // far down: all parts are loaded
  ["p3", 50],
])("a link to piece %s marks it", async (id, loaded) => {
  replies["GET /documents/:id"] = () => [
    200,
    { file_name: "a.docx", versions: [{ status: "indexed" }] },
  ];
  replies["GET /documents/:id/chunks"] = ({ params }) => [
    200,
    chunks.slice(params.offset, params.offset + params.limit),
  ];
  open(`/workspaces/w1/documents/d1?piece=${id}`);
  const text = await screen.findByText(`text ${id.slice(1)}`);
  expect(text.closest("article")).toHaveAttribute("aria-current", "true");
  expect(screen.getAllByRole("article")).toHaveLength(loaded);
});

test("a link to a piece that is gone says so", async () => {
  replies["GET /documents/:id"] = () => [
    200,
    { file_name: "a.docx", versions: [{ status: "indexed" }] },
  ];
  replies["GET /documents/:id/chunks"] = () => [200, chunks.slice(0, 2)];
  open("/workspaces/w1/documents/d1?piece=old");
  expect(await screen.findByText(/no longer exists/)).toBeInTheDocument();
});
