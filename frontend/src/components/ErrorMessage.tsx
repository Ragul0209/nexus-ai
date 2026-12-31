import { errorMessage } from "../services/api";

/** Shows nothing if there is no error. */
export function ErrorMessage({ error }: { error: unknown }) {
  if (!error) return null;
  return (
    <p role="alert" className="rounded-md bg-danger-soft px-3 py-2 text-sm text-danger">
      {errorMessage(error)}
    </p>
  );
}
