import { useState } from "react";
import { Link, useNavigate } from "react-router";

import {
  useConversations,
  useDeleteConversation,
  useRenameConversation,
} from "../hooks/useChat";
import type { Conversation } from "../types/api";
import { Button } from "./Button";
import { ConfirmDelete } from "./ConfirmDelete";
import { ErrorMessage } from "./ErrorMessage";
import { LoadError } from "./LoadError";
import { TextField } from "./TextField";

interface Props {
  workspaceId: string;
  openId: string | undefined;
}

export function ConversationList({ workspaceId, openId }: Props) {
  const list = useConversations(workspaceId);
  const conversations = list.data?.pages.flat();
  return (
    <div className="space-y-3">
      <Link
        to={`/workspaces/${workspaceId}/chat`}
        className="block rounded-md border border-line bg-panel px-4 py-2 text-center text-sm font-medium hover:border-muted"
      >
        New conversation
      </Link>
      <LoadError error={list.error} onRetry={() => list.refetch()} />
      {conversations?.length === 0 && (
        <p className="text-sm text-muted">Your conversations will appear here.</p>
      )}
      <ul className="space-y-1">
        {conversations?.map((conversation) => (
          <ConversationItem
            key={conversation.id}
            conversation={conversation}
            isOpen={conversation.id === openId}
          />
        ))}
      </ul>
      {list.hasNextPage && (
        <Button look="plain" onClick={() => list.fetchNextPage()}>
          Show more
        </Button>
      )}
    </div>
  );
}

interface ItemProps {
  conversation: Conversation;
  isOpen: boolean;
}

/** Only the open conversation can be renamed or deleted, to keep the list calm. */
function ConversationItem({ conversation, isOpen }: ItemProps) {
  const { id, workspace_id: workspaceId, title } = conversation;
  const [mode, setMode] = useState<"show" | "rename" | "delete">("show");
  const [newTitle, setNewTitle] = useState(title);
  const rename = useRenameConversation(workspaceId);
  const remove = useDeleteConversation(workspaceId);
  const navigate = useNavigate();
  const chatPath = `/workspaces/${workspaceId}/chat`;

  if (!isOpen) {
    return (
      <li>
        <Link
          to={`${chatPath}/${id}`}
          className="block truncate rounded-md px-3 py-2 text-sm hover:bg-panel"
        >
          {title}
        </Link>
      </li>
    );
  }
  return (
    <li className="rounded-md border border-line bg-panel px-3 py-2">
      <p aria-current="page" className="text-sm font-medium wrap-anywhere">
        {title}
      </p>
      {mode === "show" && (
        <div className="mt-1 flex gap-4 text-sm text-muted">
          <button
            type="button"
            className="hover:underline"
            onClick={() => {
              setNewTitle(title);
              setMode("rename");
            }}
          >
            Rename
          </button>
          <button
            type="button"
            className="hover:underline"
            onClick={() => setMode("delete")}
          >
            Delete
          </button>
        </div>
      )}
      {mode === "rename" && (
        <form
          className="mt-3 space-y-3"
          onSubmit={(event) => {
            event.preventDefault();
            rename.mutate({ id, title: newTitle }, { onSuccess: () => setMode("show") });
          }}
        >
          <TextField
            label="Title"
            autoFocus
            required
            maxLength={100}
            value={newTitle}
            onChange={(event) => setNewTitle(event.target.value)}
          />
          <ErrorMessage error={rename.error} />
          <div className="flex gap-2">
            <Button type="submit" disabled={rename.isPending || !newTitle.trim()}>
              Save
            </Button>
            <Button look="plain" onClick={() => setMode("show")}>
              Cancel
            </Button>
          </div>
        </form>
      )}
      {mode === "delete" && (
        <ConfirmDelete
          warning="This deletes the conversation with all its answers."
          label="Delete"
          isPending={remove.isPending}
          error={remove.error}
          onConfirm={() => remove.mutate(id, { onSuccess: () => navigate(chatPath) })}
          onCancel={() => {
            setMode("show");
            remove.reset();
          }}
        />
      )}
    </li>
  );
}
