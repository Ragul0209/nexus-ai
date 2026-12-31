import { useState } from "react";

import { useCreateWorkspace } from "../hooks/useWorkspaces";
import { Button } from "./Button";
import { ErrorMessage } from "./ErrorMessage";
import { TextField } from "./TextField";

export function NewWorkspaceForm() {
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const create = useCreateWorkspace();

  return (
    <form
      className="space-y-4 rounded-lg border border-line bg-panel p-4"
      onSubmit={(event) => {
        event.preventDefault();
        create.mutate(
          { name, description: description.trim() || null },
          {
            onSuccess: () => {
              setName("");
              setDescription("");
            },
          },
        );
      }}
    >
      <h2 className="font-semibold">New workspace</h2>
      <TextField
        label="Name"
        required
        maxLength={100}
        value={name}
        onChange={(event) => setName(event.target.value)}
      />
      <TextField
        label="Description (optional)"
        maxLength={2000}
        value={description}
        onChange={(event) => setDescription(event.target.value)}
      />
      <ErrorMessage error={create.error} />
      <Button type="submit" disabled={create.isPending || !name.trim()}>
        {create.isPending ? "Creating…" : "Create workspace"}
      </Button>
    </form>
  );
}
