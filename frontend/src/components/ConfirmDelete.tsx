import { Button } from "./Button";
import { ErrorMessage } from "./ErrorMessage";

interface Props {
  warning: string;
  label: string;
  isPending: boolean;
  error: unknown;
  onConfirm: () => void;
  onCancel: () => void;
}

export function ConfirmDelete(props: Props) {
  return (
    <div className="mt-4 space-y-3 border-t border-line pt-4">
      <p className="text-sm">{props.warning}</p>
      <ErrorMessage error={props.error} />
      <div className="flex gap-2">
        <Button look="danger" disabled={props.isPending} onClick={props.onConfirm}>
          {props.isPending ? "Deleting…" : props.label}
        </Button>
        <Button look="plain" autoFocus disabled={props.isPending} onClick={props.onCancel}>
          Cancel
        </Button>
      </div>
    </div>
  );
}
