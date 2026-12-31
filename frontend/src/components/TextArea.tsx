import { useId, type ComponentProps } from "react";

interface Props extends ComponentProps<"textarea"> {
  label: string;
  hint?: string;
}

/** For code and logs, so every character has the same width. */
export function TextArea({ label, hint, ...props }: Props) {
  const id = useId();
  return (
    <div>
      <label htmlFor={id} className="mb-1 block text-sm font-medium">
        {label}
      </label>
      <textarea
        id={id}
        aria-describedby={hint ? `${id}-hint` : undefined}
        spellCheck={false}
        className="w-full resize-y rounded-md border border-muted bg-panel px-3 py-2 font-mono text-sm"
        {...props}
      />
      {hint && (
        <p id={`${id}-hint`} className="mt-1 text-sm text-muted">
          {hint}
        </p>
      )}
    </div>
  );
}
