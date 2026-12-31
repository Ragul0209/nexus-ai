import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { AxiosError, type InternalAxiosRequestConfig } from "axios";
import { MemoryRouter } from "react-router";
import { beforeEach, expect, test } from "vitest";

import { App } from "./App";
import { api, tokenStore } from "./services/api";
import type { Workspace } from "./types/api";

// A small backend in memory. The real Axios settings and pages are tested.
type Reply = [status: number, data?: unknown];
let requests: { route: string; body: unknown; token: string | undefined }[];
let workspaces: Workspace[];
let replies: Record<string, (body: any, id: string) => Reply>;

function workspace(name: string, description: string | null = null): Workspace {
  return { id: name, name, description, created_at: "2026-12-31T10:00:00Z" };
}

beforeEach(() => {
  requests = [];
  workspaces = [workspace("Shop", "The online shop")];
  replies = {
    "POST /auth/login": () => [200, { access_token: "good" }],
    "POST /auth/register": () => [201, {}],
    "GET /auth/me": () => [200, { username: "Ada" }],
    "GET /workspaces": () => [200, workspaces],
    "POST /workspaces": (body) => {
      workspaces = [workspace(body.name, body.description), ...workspaces];
      return [201, workspaces[0]];
    },
    "DELETE /workspaces/:id": (_, id) => {
      workspaces = workspaces.filter((item) => item.id !== id);
      return [204];
    },
  };
  api.defaults.adapter = async (config: InternalAxiosRequestConfig) => {
    const [, first, second] = config.url!.split("/");
    const isItem = first === "workspaces" && second;
    const route = `${config.method!.toUpperCase()} ${isItem ? "/workspaces/:id" : config.url}`;
    const body = config.data?.startsWith?.("{") ? JSON.parse(config.data) : config.data;
    requests.push({ route, body, token: config.headers.Authorization as string });
    const [status, data] = replies[route]!(body, second ?? "");
    const response = { status, data, statusText: "", headers: {}, config };
    if (status < 400) return response;
    throw new AxiosError("failed", undefined, config, null, response);
  };
});

function open(path = "/") {
  render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>,
  );
  return userEvent.setup();
}

async function fillLogin(user: ReturnType<typeof userEvent.setup>) {
  await user.type(screen.getByLabelText("Email"), "ada@example.com");
  await user.type(screen.getByLabelText("Password"), "correct horse");
  await user.click(screen.getByRole("button", { name: "Log in" }));
}

test("without a login you see the login page, and then your workspaces", async () => {
  const user = open();
  expect(screen.getByRole("heading", { name: "Log in" })).toBeInTheDocument();
  expect(requests).toEqual([]);

  await fillLogin(user);
  expect(await screen.findByText("The online shop")).toBeInTheDocument();
  expect(await screen.findByText("Ada")).toBeInTheDocument();
  expect(String(requests[0]!.body)).toBe(
    "username=ada%40example.com&password=correct+horse",
  );
  expect(requests.at(-1)!.token).toBe("Bearer good");
});

test("a wrong password shows the reason", async () => {
  replies["POST /auth/login"] = () => [401, { detail: "Incorrect email or password" }];
  const user = open();
  await fillLogin(user);
  expect(await screen.findByRole("alert")).toHaveTextContent("Incorrect email or password");
  expect(screen.queryByText(/session has expired/)).not.toBeInTheDocument();
  expect(tokenStore.get()).toBeNull();
});

test("registering also logs you in", async () => {
  const user = open("/register");
  await user.type(screen.getByLabelText("Name"), "Ada");
  await user.type(screen.getByLabelText("Email"), "ada@example.com");
  await user.type(screen.getByLabelText("Password"), "correct horse");
  await user.click(screen.getByRole("button", { name: "Create account" }));
  expect(await screen.findByText("Shop")).toBeInTheDocument();
  expect(requests[0]!.body).toEqual({
    username: "Ada",
    email: "ada@example.com",
    password: "correct horse",
  });
});

test("rejected input names the field", async () => {
  replies["POST /auth/register"] = () => [
    422,
    { detail: [{ loc: ["body", "email"], msg: "not a valid email" }] },
  ];
  const user = open("/register");
  await user.type(screen.getByLabelText("Name"), "Ada");
  await user.type(screen.getByLabelText("Email"), "ada@example");
  await user.type(screen.getByLabelText("Password"), "correct horse");
  await user.click(screen.getByRole("button", { name: "Create account" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("email: not a valid email");
});

test("an expired session leads back to the login", async () => {
  tokenStore.set("old");
  replies["GET /workspaces"] = () => [401, { detail: "Invalid or expired token" }];
  open();
  expect(await screen.findByText(/session has expired/)).toBeInTheDocument();
  expect(tokenStore.get()).toBeNull();
});

test("after logging out, the next user does not see old data", async () => {
  tokenStore.set("good");
  const user = open();
  await screen.findByText("Shop");
  await user.click(screen.getByRole("button", { name: "Log out" }));
  expect(tokenStore.get()).toBeNull();

  workspaces = [];
  await fillLogin(user);
  expect(await screen.findByText(/no workspace yet/)).toBeInTheDocument();
  expect(screen.queryByText("Shop")).not.toBeInTheDocument();
});

test("create a workspace", async () => {
  tokenStore.set("good");
  const user = open();
  const button = screen.getByRole("button", { name: "Create workspace" });
  expect(button).toBeDisabled();
  await user.type(screen.getByLabelText("Name"), "Bank");
  await user.click(button);
  expect(await screen.findByRole("heading", { name: "Bank" })).toBeInTheDocument();
  expect(screen.getByLabelText("Name")).toHaveValue("");
  const sent = requests.find((item) => item.route === "POST /workspaces");
  expect(sent!.body).toEqual({ name: "Bank", description: null });
});

test("a name that is taken keeps what you typed", async () => {
  tokenStore.set("good");
  replies["POST /workspaces"] = () => [409, { detail: "You already have this name" }];
  const user = open();
  await user.type(screen.getByLabelText("Name"), "Shop");
  await user.click(screen.getByRole("button", { name: "Create workspace" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("You already have this name");
  expect(screen.getByLabelText("Name")).toHaveValue("Shop");
});

test("deleting asks first", async () => {
  tokenStore.set("good");
  const user = open();
  await user.click(await screen.findByRole("button", { name: "Delete Shop" }));
  await user.click(screen.getByRole("button", { name: "Cancel" }));
  expect(requests.some((item) => item.route.startsWith("DELETE"))).toBe(false);

  await user.click(screen.getByRole("button", { name: "Delete Shop" }));
  await user.click(screen.getByRole("button", { name: "Delete workspace" }));
  await waitFor(() => expect(screen.queryByText("Shop")).not.toBeInTheDocument());
  expect(screen.getByText(/no workspace yet/)).toBeInTheDocument();
});

test("a server that is off gives a clear message", async () => {
  tokenStore.set("good");
  replies["GET /workspaces"] = () => [500, ""];
  open();
  const list = screen.getByRole("region", { name: "Your workspaces" });
  expect(await within(list).findByRole("alert", {}, { timeout: 4000 })).toHaveTextContent(
    "Check that the backend is running",
  );
  expect(tokenStore.get()).toBe("good");
});

test("unknown addresses", () => {
  open("/nothing");
  expect(screen.getByRole("heading", { name: "Page not found" })).toBeInTheDocument();
});
