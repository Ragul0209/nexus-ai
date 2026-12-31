import { useRef, useState, type ChangeEvent } from "react";

import { useUploads } from "../hooks/useUploads";
import { ACCEPTED_TYPES, filesOfFolder, joinFolders, type FileToUpload } from "../services/files";
import { Button } from "./Button";
import { TextField } from "./TextField";

export function UploadPanel({ workspaceId }: { workspaceId: string }) {
  const { progress, isUploading, start, stop } = useUploads(workspaceId);
  const [folder, setFolder] = useState("");
  const [skipped, setSkipped] = useState(0);
  const [isOver, setIsOver] = useState(false);
  const fileInput = useRef<HTMLInputElement>(null);
  const folderInput = useRef<HTMLInputElement>(null);

  function upload(files: FileToUpload[], leftOut = 0) {
    setSkipped(leftOut);
    void start(
      files.map((item) => ({ ...item, folder: joinFolders(folder, item.folder) })),
    );
  }

  function takeFiles(event: ChangeEvent<HTMLInputElement>): File[] {
    const files = [...(event.target.files ?? [])];
    event.target.value = ""; // so that the same file can be chosen again
    return files;
  }

  return (
    <section
      aria-label="Upload"
      onDragOver={(event) => {
        event.preventDefault();
        setIsOver(true);
      }}
      onDragLeave={() => setIsOver(false)}
      onDrop={(event) => {
        event.preventDefault();
        setIsOver(false);
        if (isUploading) return;
        upload([...event.dataTransfer.files].map((file) => ({ file, folder: "" })));
      }}
      className={`space-y-4 rounded-lg border bg-panel p-4 ${isOver ? "border-accent" : "border-line"}`}
    >
      <h2 className="font-semibold">Add documents</h2>
      <p className="text-sm text-muted">
        Drop files here or choose them. PDF, Word, text, Markdown and Python, up to 20 MB
        each. A file with the same name becomes a new version.
      </p>
      <input
        ref={fileInput}
        type="file"
        multiple
        hidden
        accept={ACCEPTED_TYPES.join(",")}
        aria-label="Files"
        onChange={(event) => upload(takeFiles(event).map((file) => ({ file, folder: "" })))}
      />
      <input
        ref={folderInput}
        type="file"
        hidden
        // Not a standard attribute, but every current browser knows it.
        {...{ webkitdirectory: "" }}
        aria-label="Project folder"
        onChange={(event) => {
          const { useful, skipped: leftOut } = filesOfFolder(takeFiles(event));
          upload(useful, leftOut);
        }}
      />
      <TextField
        label="Folder (optional)"
        placeholder="app/services"
        hint="Where the files are in their project"
        maxLength={200}
        value={folder}
        onChange={(event) => setFolder(event.target.value)}
      />
      <div className="flex flex-wrap gap-2">
        <Button disabled={isUploading} onClick={() => fileInput.current?.click()}>
          Choose files
        </Button>
        <Button
          look="plain"
          disabled={isUploading}
          onClick={() => folderInput.current?.click()}
        >
          Choose a project folder
        </Button>
      </div>

      {progress && (
        <div className="space-y-2 border-t border-line pt-4 text-sm">
          {isUploading ? (
            <>
              <p className="wrap-anywhere">
                Uploading {progress.done + 1} of {progress.total}:{" "}
                <span className="font-mono">{progress.current}</span>
              </p>
              <progress
                className="h-2 w-full accent-accent"
                aria-label="Upload progress"
                max={progress.total}
                value={progress.done}
              />
              <p className="text-muted">Keep this page open until it is finished.</p>
              <Button look="plain" onClick={stop}>
                Stop
              </Button>
            </>
          ) : (
            <p role="status">
              {progress.wasStopped && "Stopped. "}
              {progress.done - progress.failed.length} of {progress.total} uploaded.
              {skipped > 0 && ` ${skipped} other files in the folder were skipped.`}
            </p>
          )}
          {progress.failed.length > 0 && (
            <ul role="alert" className="max-h-60 space-y-1 overflow-auto text-danger">
              {progress.failed.map((item, index) => (
                <li key={index} className="wrap-anywhere">
                  <span className="font-mono">{item.name}</span>: {item.reason}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </section>
  );
}
