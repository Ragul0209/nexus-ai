// The backend checks all of this again. Here it only saves time.
export const ACCEPTED_TYPES = [".pdf", ".docx", ".txt", ".md", ".py"];
const MAX_MEGABYTES = 20;

const SKIPPED_FOLDERS = new Set([
  "node_modules",
  "venv",
  "env",
  "__pycache__",
  "site-packages",
  "dist",
  "build",
]);

export interface FileToUpload {
  file: File;
  folder: string; // "" or for example "app/services"
}

/** Why a file cannot be uploaded; null if it can. */
export function problemWith(file: File): string | null {
  const name = file.name.toLowerCase();
  if (!ACCEPTED_TYPES.some((type) => name.endsWith(type))) {
    return `Only ${ACCEPTED_TYPES.join(", ")} files are supported`;
  }
  if (file.size === 0) return "The file is empty";
  if (file.size > MAX_MEGABYTES * 1024 * 1024) {
    return `The file is larger than ${MAX_MEGABYTES} MB`;
  }
  return null;
}

/** The useful files of a chosen folder, and how many were left out. */
export function filesOfFolder(files: File[]): { useful: FileToUpload[]; skipped: number } {
  const useful = files
    .map((file) => ({
      file,
      folder: file.webkitRelativePath.split("/").slice(0, -1).join("/"),
    }))
    .filter(
      ({ file, folder }) =>
        problemWith(file) === null &&
        !folder.split("/").some((part) => part.startsWith(".") || SKIPPED_FOLDERS.has(part)),
    );
  return { useful, skipped: files.length - useful.length };
}

export function joinFolders(...folders: string[]): string {
  return folders
    .map((folder) => folder.trim())
    .filter(Boolean)
    .join("/");
}

export function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}
