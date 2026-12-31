import { render } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { AxiosError, type InternalAxiosRequestConfig } from "axios";
import { MemoryRouter } from "react-router";

import { App } from "./App";
import { api } from "./services/api";

// A small backend in memory, for tests only. Everything else is real: the
// pages, the hooks and the Axios settings.

export interface FakeRequest {
  route: string; // "GET /documents/:id/chunks"
  id: string;
  body: any;
  params: Record<string, any>;
  token: string | undefined;
}
type Reply = [status: number, data?: unknown];

export let requests: FakeRequest[] = [];
export let replies: Record<string, (request: FakeRequest) => Reply | Promise<Reply>> = {};

export function startFakeBackend(newReplies: typeof replies) {
  requests = [];
  replies = { "GET /auth/me": () => [200, { username: "Ada" }], ...newReplies };
  api.defaults.adapter = answer;
}

async function answer(config: InternalAxiosRequestConfig) {
  const parts = config.url!.split("/"); // ["", "documents", "<id>", "chunks"]
  let id = "";
  const hasId = parts.length > 2 && parts[1] !== "auth" && !["upload", "history"].includes(parts[2]!);
  if (hasId) [id, parts[2]] = [parts[2]!, ":id"];
  const data = config.data;
  const request: FakeRequest = {
    route: `${config.method!.toUpperCase()} ${parts.join("/")}`,
    id,
    body: typeof data === "string" && data.startsWith("{") ? JSON.parse(data) : data,
    params: config.params ?? {},
    token: config.headers.Authorization as string | undefined,
  };
  requests.push(request);
  const reply = replies[request.route];
  if (!reply) throw new Error(`The test has no reply for ${request.route}`);
  const [status, body] = await reply(request);
  const response = { status, data: body, statusText: "", headers: {}, config };
  if (status < 400) return response;
  throw new AxiosError("failed", undefined, config, null, response);
}

export function open(path = "/") {
  render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>,
  );
  return userEvent.setup();
}
