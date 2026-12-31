import type { ComponentProps } from "react";

const STYLES = {
  primary: "bg-accent text-on-accent hover:bg-accent-strong",
  plain: "border border-line bg-panel hover:border-muted",
  danger: "border border-danger text-danger hover:bg-danger-soft",
};

interface Props extends ComponentProps<"button"> {
  look?: keyof typeof STYLES;
}

export function Button({ look = "primary", className = "", ...props }: Props) {
  return (
    <button
      type="button"
      className={`rounded-md px-4 py-2 text-sm font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-60 ${STYLES[look]} ${className}`}
      {...props}
    />
  );
}
