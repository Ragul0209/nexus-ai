import { useEffect, useState } from "react";

/** For the language model, which needs up to a minute. Counts the seconds. */
export function Waiting({ text }: { text: string }) {
  const [seconds, setSeconds] = useState(0);
  useEffect(() => {
    const timer = setInterval(() => setSeconds((value) => value + 1), 1000);
    return () => clearInterval(timer);
  }, []);
  return (
    <div role="status" className="rounded-lg border border-line bg-panel p-4 text-sm text-muted">
      {text} This can take a minute.{" "}
      {/* Not read aloud every second. */}
      <span aria-live="off" className="font-mono">
        {seconds} s
      </span>
    </div>
  );
}
