import { Button } from "./Button";
import { ErrorMessage } from "./ErrorMessage";

/** For a page or list that could not be loaded. Shows nothing without an error. */
export function LoadError({ error, onRetry }: { error: unknown; onRetry: () => void }) {
  if (!error) return null;
  return (
    <div className="space-y-3">
      <ErrorMessage error={error} />
      <Button look="plain" onClick={onRetry}>
        Try again
      </Button>
    </div>
  );
}
