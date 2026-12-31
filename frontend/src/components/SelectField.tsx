import type { ComponentProps } from "react";

interface Props extends ComponentProps<"select"> {
  label: string;
}

export function SelectField({ label, children, ...props }: Props) {
  return (
    <label className="block min-w-0 text-sm font-medium">
      {label}
      <select
        className="mt-1 block w-full rounded-md border border-muted bg-panel px-3 py-2 font-normal disabled:opacity-60"
        {...props}
      >
        {children}
      </select>
    </label>
  );
}
