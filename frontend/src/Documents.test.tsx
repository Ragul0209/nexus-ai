import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, expect, test } from "vitest";

import { tokenStore } from "./services/api";
import { open, replies, requests, startFakeBackend } from "./test-backend";
import type { Chunk, VersionStatus, WorkspaceDocument } from "./types/api";

let documents: WorkspaceDocument[];

function makeDocument(name: string, status: VersionStatus, version = 1): WorkspaceDocument {
  return {
    id: name,
    workspace_id: "w1",
    file_name: name,
    file_type: "md",
    created_at: "2026-12-31T10:00:00Z",
    versions: [
      {
        version_number: version,
        status,
        file_size: 2048,
        text_page_count: null,
        character_count: 2000,
        created_at: "2026-12-31T10:00:00Z",
      },
    ],
  };
}

beforeEach(() => {
  tokenStore.set("good");
  documents = [makeDocument("guide.md", "indexed", 2)];
  startFakeBackend({
    "GET /workspaces/:id": () => [200, { id: "w1", name: "Shop" }],
    "GET /documents": () => [200, documents],
    "GET /documents/:id": ({ id }) => [200, documents.find((item) => item.id === id)],
    "POST /documents/upload": ({ body, params }) => {
      const name = [params.folder, body.get("file").name].filter(Boolean).join("/");
      documents = [makeDocument(name, "indexed"), ...documents];
      return [201, documents[0]];
    },
    "POST /documents/:id/reindex": ({ id }) => {
      documents = [makeDocument(id, "indexed")];
      return [202, documents[0]];
    },
    "DELETE /documents/:id": ({ id }) => {
      documents = documents.filter((item) => item.id !== id);
      return [204];
    },
  });
});

const uploads = () => requests.filter((item) => item.route === "POST /documents/upload");

function choose(label: string, files: File[]) {
  fireEvent.change(screen.getByLabelText(label), { target: { files } });
}

function fileInFolder(path: string, text = "text"): File {
  const file = new File([text], path.split("/").at(-1)!);
  Object.defineProperty(file, "webkitRelativePath", { value: path });
  return file;
}

test("the list shows what is known about a document", async () => {
  open("/workspaces/w1");
  expect(await screen.findByRole("heading", { name: "Shop" })).toBeInTheDocument();
  const row = (await screen.findByText("guide.md")).closest("li")!;
  expect(row).toHaveTextContent("2 KB · version 2");
  expect(row).toHaveTextContent("Ready");
  expect(requests.find((item) => item.route === "GET /documents")!.params).toEqual({
    workspace_id: "w1",
  });
});

test("a bad file does not stop the others", async () => {
  const upload = replies["POST /documents/upload"]!;
  replies["POST /documents/upload"] = (request) =>
    request.body.get("file").name === "copy.md"
      ? [409, { detail: "This content is already uploaded as 'guide.md'" }]
      : upload(request);
  open("/workspaces/w1");
  choose("Files", [
    new File(["a"], "copy.md"),
    new File(["a"], "picture.png"),
    new File([], "empty.txt"),
    new File(["a"], "new.md"),
  ]);

  expect(await screen.findByText(/1 of 4 uploaded/)).toBeInTheDocument();
  const problems = screen.getByRole("alert");
  expect(problems).toHaveTextContent("copy.md: This content is already uploaded");
  expect(problems).toHaveTextContent("picture.png: Only .pdf");
  expect(problems).toHaveTextContent("empty.txt: The file is empty");
  expect(await screen.findByText("new.md")).toBeInTheDocument();
  expect(uploads()).toHaveLength(2); // the other two were never sent
});

test("a project folder keeps its paths and leaves out what is not useful", async () => {
  open("/workspaces/w1");
  choose("Project folder", [
    fileInFolder("shop/app/orders.py"),
    fileInFolder("shop/README.md"),
    fileInFolder("shop/app/__init__.py", ""),
    fileInFolder("shop/logo.png"),
    fileInFolder("shop/venv/lib/tool.py"),
    fileInFolder("shop/.git/notes.txt"),
  ]);
  expect(await screen.findByText(/2 of 2 uploaded/)).toHaveTextContent(
    "4 other files in the folder were skipped",
  );
  expect(uploads().map((item) => item.params.folder)).toEqual(["shop/app", "shop"]);
});

test("the folder field and dropping files", async () => {
  const user = open("/workspaces/w1");
  await user.type(screen.getByLabelText("Folder (optional)"), " app ");
  fireEvent.drop(screen.getByRole("region", { name: "Upload" }), {
    dataTransfer: { files: [new File(["a"], "a.py")] },
  });
  expect(await screen.findByText("app/a.py", { selector: "a" })).toBeInTheDocument();
});

test("stopping an upload", async () => {
  let finish = () => {};
  replies["POST /documents/upload"] = () =>
    new Promise((resolve) => (finish = () => resolve([201, {}])));
  const user = open("/workspaces/w1");
  choose("Files", [new File(["a"], "a.md"), new File(["b"], "b.md")]);
  await user.click(await screen.findByRole("button", { name: "Stop" }));
  finish();
  expect(await screen.findByText(/Stopped/)).toHaveTextContent("1 of 2 uploaded");
  expect(uploads()).toHaveLength(1);
});

test("the list follows the indexing until it is finished", async () => {
  documents = [makeDocument("guide.md", "chunked")];
  open("/workspaces/w1");
  expect(await screen.findByText("Waiting")).toBeInTheDocument();
  expect(screen.getByText(/1 still being indexed/)).toBeInTheDocument();
  documents = [makeDocument("guide.md", "indexed")];
  expect(await screen.findByText("Ready", {}, { timeout: 4000 })).toBeInTheDocument();

  const count = requests.length;
  await new Promise((resolve) => setTimeout(resolve, 2300));
  expect(requests).toHaveLength(count); // nothing left to wait for
});

test("a failed document can be tried again", async () => {
  documents = [makeDocument("guide.md", "failed")];
  const user = open("/workspaces/w1");
  expect(await screen.findByText(/Indexing failed/)).toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "Index guide.md again" }));
  expect(await screen.findByText("Ready")).toBeInTheDocument();
});

test("deleting a document asks first", async () => {
  const user = open("/workspaces/w1");
  await user.click(await screen.findByRole("button", { name: "Delete guide.md" }));
  expect(requests.some((item) => item.route.startsWith("DELETE"))).toBe(false);
  await user.click(screen.getByRole("button", { name: "Delete document" }));
  expect(await screen.findByText(/no documents yet/)).toBeInTheDocument();
});

test("many documents can be filtered by name", async () => {
  documents = Array.from({ length: 9 }, (_, n) => makeDocument(`file${n}.md`, "indexed"));
  const user = open("/workspaces/w1");
  await user.type(await screen.findByLabelText("Find by name"), "FILE3");
  const list = screen.getByRole("region", { name: "Documents" });
  await waitFor(() => expect(within(list).getAllByRole("listitem")).toHaveLength(1));
});

test("the pieces of a document are loaded in parts, as plain text", async () => {
  const all: Chunk[] = Array.from({ length: 60 }, (_, n) => ({
    id: `c${n}`,
    chunk_index: n,
    page_number: null,
    start_line: n + 1,
    end_line: n + 2,
    symbol: n === 0 ? "Order.total" : null,
    token_count: 5,
    content: n === 0 ? "<img src=x onerror=alert(1)>" : `text ${n}`,
  }));
  replies["GET /documents/:id/chunks"] = ({ params }) => [
    200,
    all.slice(params.offset, params.offset + params.limit),
  ];
  const user = open("/workspaces/w1");
  await user.click(await screen.findByRole("link", { name: "guide.md" }));

  expect(await screen.findByText("<img src=x onerror=alert(1)>")).toBeInTheDocument();
  expect(document.querySelector("img")).toBeNull();
  expect(screen.getByText("Order.total").closest("h2")).toHaveTextContent(
    "Piece 1 · lines 1–2",
  );
  expect(screen.getAllByRole("article")).toHaveLength(50);
  await user.click(screen.getByRole("button", { name: "Show more" }));
  await waitFor(() => expect(screen.getAllByRole("article")).toHaveLength(60));
  expect(screen.queryByRole("button", { name: "Show more" })).not.toBeInTheDocument();
});

test("a workspace that does not exist", async () => {
  replies["GET /workspaces/:id"] = () => [404, { detail: "Workspace not found" }];
  replies["GET /documents"] = () => [404, { detail: "Workspace not found" }];
  open("/workspaces/w2");
  expect(await screen.findByRole("alert")).toHaveTextContent("Workspace not found");
  expect(screen.queryByText("Add documents")).not.toBeInTheDocument();
});
