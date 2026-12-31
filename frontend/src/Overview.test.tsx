import { screen, within } from "@testing-library/react";
import { beforeEach, expect, test } from "vitest";

import { tokenStore } from "./services/api";
import { emptyDashboard, open, replies, startFakeBackend } from "./test-backend";
import type { BenchmarkResults, Dashboard, Scores } from "./types/api";

const time = "2026-12-31T10:00:00Z";
const inShop = { workspace_id: "w1", workspace_name: "Shop" };
const dashboard: Dashboard = {
  workspaces: 1,
  documents: 12,
  indexed: 11,
  waiting: 0,
  failed: 1,
  recent_conversations: [{ id: "c1", title: "What is it?", updated_at: time, ...inShop }],
  recent_activity: [
    { kind: "search", text: "token", created_at: time, document_id: null, ...inShop },
    { kind: "upload", text: "plan.md", created_at: time, document_id: "d1", ...inShop },
  ],
};

function scores(value: number, median_ms: number): Scores {
  return {
    questions: 44,
    first_is_correct: value,
    found_in_top_5: value,
    recall_at_5: value,
    precision_at_5: value / 2,
    mrr_at_10: value,
    ndcg_at_10: value,
    found_in_chat_text: value,
    median_ms,
  };
}

const results: BenchmarkResults = {
  retrieval: {
    created_at: time,
    commit: "365f9fb506",
    documents: 59,
    chunks: 280,
    methods: [
      { method: "dense", overall: scores(0.5, 40), by_kind: { code: scores(0.9, 40) } },
      { method: "reranked", overall: scores(0.72, 1000), by_kind: {} },
    ],
    questions: [
      { id: 1, question: "Why?", correct_chunks: 1, ranks: { dense: [3], reranked: [] } },
    ],
  },
  answers: null,
};

beforeEach(() => {
  tokenStore.set("good");
  startFakeBackend({
    "GET /workspaces": () => [200, []],
    "GET /dashboard": () => [200, dashboard],
    "GET /evaluation/results": () => [200, results],
  });
});

test("the home page shows numbers and recent work", async () => {
  open();
  expect(await screen.findByText("Ready to search")).toBeInTheDocument();
  expect(screen.getByText("Failed").parentElement).toHaveTextContent("1");
  expect(screen.queryByText("Being indexed")).not.toBeInTheDocument(); // zero
  const linkTo = (name: string) => screen.getByRole("link", { name }).getAttribute("href");
  expect(linkTo("What is it?")).toBe("/workspaces/w1/chat/c1");
  expect(linkTo("token")).toBe("/workspaces/w1/search");
  expect(linkTo("plan.md")).toBe("/workspaces/w1/documents/d1");
});

test("a new user sees no empty numbers", async () => {
  replies["GET /dashboard"] = () => [200, emptyDashboard];
  open();
  expect(await screen.findByText(/no workspace yet/)).toBeInTheDocument();
  expect(screen.queryByText("Ready to search")).not.toBeInTheDocument();
  expect(screen.queryByText("Recent activity")).not.toBeInTheDocument();
});

test("the workspaces still work if the numbers do not", async () => {
  replies["GET /dashboard"] = () => [400, { detail: "No numbers" }];
  open();
  expect(await screen.findByRole("alert")).toHaveTextContent("No numbers");
  expect(await screen.findByText(/no workspace yet/)).toBeInTheDocument();
});

test("the benchmark compares the methods by any score", async () => {
  const user = open("/benchmark");
  const bars = () =>
    within(screen.getByRole("list", { name: "Chart" }))
      .getAllByRole("listitem")
      .map((item) => [
        item.textContent,
        item.querySelector<HTMLElement>("[style]")!.style.width,
      ]);
  await screen.findByRole("list", { name: "Chart" });
  expect(bars()).toEqual([
    ["Meaning0.50", "50%"],
    ["Reranked0.72", "72%"],
  ]);
  await user.selectOptions(screen.getByLabelText("Score"), "Time");
  expect(bars()).toEqual([
    ["Meaning40 ms", "4%"],
    ["Reranked1,000 ms", "100%"],
  ]);
  await user.selectOptions(screen.getByLabelText("Questions"), "Code");
  expect(bars()).toEqual([["Meaning40 ms", "100%"]]);
  expect(screen.getByRole("table", { name: "Every question", hidden: true })).toHaveTextContent(
    "Why?3–",
  );
  expect(screen.getByText(/answer benchmark was never run/)).toBeInTheDocument();
});
