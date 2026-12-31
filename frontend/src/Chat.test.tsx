import { screen, waitFor, within } from "@testing-library/react";
import { beforeEach, expect, test } from "vitest";

import { tokenStore } from "./services/api";
import { open, replies, requests, startFakeBackend } from "./test-backend";
import type { Citation, ConversationDetail, Message } from "./types/api";

let conversations: ConversationDetail[];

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

function message(content: string, extra: Partial<Message> = {}): Message {
  return {
    id: content,
    role: "user",
    content,
    answered: null,
    standalone_question: null,
    citations: [],
    created_at: "2026-12-31T10:00:00Z",
    ...extra,
  };
}

function conversation(id: string, title: string, messages: Message[]): ConversationDetail {
  const time = "2026-12-31T10:00:00Z";
  return { id, workspace_id: "w1", title, created_at: time, updated_at: time, messages };
}

const answer = (content: string, extra: Partial<Message> = {}) =>
  message(content, { role: "assistant", answered: true, citations: [citation], ...extra });

beforeEach(() => {
  tokenStore.set("good");
  conversations = [
    conversation("old", "Old talk", [message("What is it?"), answer("Use `total` now.")]),
  ];
  startFakeBackend({
    "GET /workspaces/:id": () => [200, { id: "w1", name: "Shop" }],
    "GET /conversations": () => [200, conversations],
    "GET /conversations/:id": ({ id }) => {
      const found = conversations.find((item) => item.id === id);
      return found ? [200, found] : [404, { detail: "Conversation not found" }];
    },
    "POST /chat": ({ body }) => {
      let found = conversations.find((item) => item.id === body.conversation_id);
      if (!found) {
        found = conversation("new1", body.question, []);
        conversations = [found, ...conversations];
      }
      found.messages = [
        ...found.messages,
        message(body.question),
        answer(`Answer to ${body.question}`, {
          standalone_question: body.conversation_id && "How long is a token valid?",
        }),
      ];
      return [200, { conversation_id: found.id }];
    },
    "PATCH /conversations/:id": ({ id, body }) => {
      conversations = conversations.map((c) => (c.id === id ? { ...c, ...body } : c));
      return [200, {}];
    },
    "DELETE /conversations/:id": ({ id }) => {
      conversations = conversations.filter((item) => item.id !== id);
      return [204];
    },
  });
});

const chats = () => requests.filter((item) => item.route === "POST /chat");

test("the first question starts a conversation, the next one continues it", async () => {
  const user = open("/workspaces/w1/chat");
  await user.type(screen.getByLabelText("Your question"), "Where is the total?{Enter}");
  expect(await screen.findByText("Answer to Where is the total?")).toBeInTheDocument();
  expect(chats()[0]!.body).toEqual({
    workspace_id: "w1",
    conversation_id: null,
    question: "Where is the total?",
  });
  const list = screen.getByRole("complementary", { name: "Conversations" });
  await waitFor(() => expect(list).toHaveTextContent("Where is the total?"));

  const box = screen.getByLabelText("Your question");
  expect(box).toHaveValue("");
  await user.type(box, "How long is it valid?{Enter}");
  expect(await screen.findByText("Answer to How long is it valid?")).toBeInTheDocument();
  expect(screen.getByText("Understood as: How long is a token valid?")).toBeInTheDocument();
  expect(chats()[1]!.body.conversation_id).toBe("new1");
  expect(box).toHaveValue("");
});

test("sources lead to the exact piece", async () => {
  open("/workspaces/w1/chat/old");
  const sources = await screen.findByRole("region", { name: "Sources" });
  expect(sources).toHaveTextContent("lines 5–6 · total");
  expect(sources).toHaveTextContent("return sum(prices)");
  expect(within(sources).getByRole("link")).toHaveAttribute(
    "href",
    "/workspaces/w1/documents/d1?piece=c7",
  );
  expect(screen.getByText("total", { selector: "code" })).toBeInTheDocument();
});

test("while waiting, the question is shown and nothing can be sent twice", async () => {
  let finish = () => {};
  const reply = replies["POST /chat"]!;
  replies["POST /chat"] = (request) =>
    new Promise((resolve) => (finish = () => resolve(reply(request) as [number])));
  const user = open("/workspaces/w1/chat");
  await user.type(screen.getByLabelText("Your question"), "Why?{Enter}");
  expect(await screen.findByText(/can take a minute/)).toBeInTheDocument();
  expect(screen.getByLabelText("Your question")).toBeDisabled();
  expect(screen.getByRole("button", { name: "Ask" })).toBeDisabled();

  // Another conversation must not show this waiting question.
  await user.click(await screen.findByRole("link", { name: "Old talk" }));
  expect(await screen.findByText("What is it?")).toBeInTheDocument();
  expect(screen.queryByText(/can take a minute/)).not.toBeInTheDocument();

  // The answer appears in the list, without taking the user away.
  finish();
  expect(await screen.findByRole("link", { name: "Why?" })).toBeInTheDocument();
  expect(screen.getByText("What is it?")).toBeInTheDocument();
});

test("after an error the question is still there", async () => {
  replies["POST /chat"] = () => [503, { detail: "Ollama is not running" }];
  const user = open("/workspaces/w1/chat");
  await user.type(screen.getByLabelText("Your question"), "Why?{Enter}");
  expect(await screen.findByRole("alert")).toHaveTextContent("Ollama is not running");
  expect(screen.getByLabelText("Your question")).toHaveValue("Why?");
});

test("Shift+Enter makes a new line, and empty questions are not sent", async () => {
  const user = open("/workspaces/w1/chat");
  const box = screen.getByLabelText("Your question");
  await user.type(box, "  {Enter}");
  await user.type(box, "a{Shift>}{Enter}{/Shift}b");
  expect(box).toHaveValue("  a\nb");
  expect(chats()).toHaveLength(0);
});

test("rename and delete a conversation", async () => {
  const user = open("/workspaces/w1/chat/old");
  await user.click(await screen.findByRole("button", { name: "Rename" }));
  await user.clear(screen.getByLabelText("Title"));
  await user.type(screen.getByLabelText("Title"), "Totals{Enter}");
  expect(await screen.findByText("Totals")).toBeInTheDocument();

  await user.click(screen.getByRole("button", { name: "Delete" }));
  await user.click(screen.getByRole("button", { name: "Delete" }));
  expect(await screen.findByText(/conversations will appear here/)).toBeInTheDocument();
  expect(screen.getByText(/Ask something about the documents/)).toBeInTheDocument();
});

test("a conversation that does not exist", async () => {
  open("/workspaces/w1/chat/nope");
  expect(await screen.findByRole("alert")).toHaveTextContent("Conversation not found");
});
