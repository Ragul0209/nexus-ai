import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";

import { errorMessage, tokenStore } from "../services/api";
import { uploadDocument } from "../services/documents";
import { joinFolders, problemWith, type FileToUpload } from "../services/files";
import { documentsKey } from "./useDocuments";

export interface UploadProgress {
  total: number;
  done: number; // uploaded or failed
  current: string | null; // null: finished
  failed: { name: string; reason: string }[];
  wasStopped: boolean;
}

/** Uploads files one after the other. A bad file does not stop the others. */
export function useUploads(workspaceId: string) {
  const client = useQueryClient();
  const [progress, setProgress] = useState<UploadProgress | null>(null);
  const shouldStop = useRef(false);

  // Leaving the page stops after the current file.
  useEffect(() => {
    shouldStop.current = false;
    return () => {
      shouldStop.current = true;
    };
  }, []);

  async function start(files: FileToUpload[]) {
    shouldStop.current = false;
    const state: UploadProgress = {
      total: files.length,
      done: 0,
      current: null,
      failed: [],
      wasStopped: false,
    };
    for (const { file, folder } of files) {
      // Without a token the user has logged out.
      if (shouldStop.current || !tokenStore.get()) {
        state.wasStopped = true;
        break;
      }
      const name = joinFolders(folder, file.name);
      setProgress({ ...state, current: name });
      let reason = problemWith(file);
      if (reason === null) {
        try {
          await uploadDocument(workspaceId, file, folder);
          void client.invalidateQueries({ queryKey: documentsKey(workspaceId) });
        } catch (error) {
          reason = errorMessage(error);
        }
      }
      if (reason !== null) state.failed = [...state.failed, { name, reason }];
      state.done += 1;
    }
    setProgress({ ...state, current: null });
  }

  return {
    progress,
    isUploading: progress !== null && progress.current !== null,
    start,
    stop: () => {
      shouldStop.current = true;
    },
  };
}
