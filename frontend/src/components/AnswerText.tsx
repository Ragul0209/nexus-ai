/**
 * Text of the language model. `code` in backticks gets another font.
 * It is never inserted as HTML, whatever the model or a document says.
 */
export function AnswerText({ text }: { text: string }) {
  // Every second part was between backticks.
  const parts = text.split(/`([^`\n]+)`/);
  return (
    <p className="wrap-anywhere whitespace-pre-line">
      {parts.map((part, index) =>
        index % 2 === 1 ? (
          <code key={index} className="rounded bg-page px-1 py-0.5 font-mono text-[0.9em]">
            {part}
          </code>
        ) : (
          part
        ),
      )}
    </p>
  );
}
