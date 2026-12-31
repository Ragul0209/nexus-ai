import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router";

import { useAsk, useConversation } from "../hooks/useChat";
import type { Message } from "../types/api";
import { AnswerText } from "./AnswerText";
import { Button } from "./Button";
import { CitationList } from "./CitationList";
import { ErrorMessage } from "./ErrorMessage";
import { LoadError } from "./LoadError";

interface Props {
  workspaceId: string;
  conversationId: string | undefined; // undefined: a new conversation
}

export function ChatThread({ workspaceId, conversationId }: Props) {
  const conversation = useConversation(conversationId);
  const ask = useAsk(workspaceId, conversationId);
  const [question, setQuestion] = useState("");
  const navigate = useNavigate();
  const end = useRef<HTMLDivElement>(null);
  const messages = conversation.data?.messages ?? [];

  useEffect(() => {
    if (messages.length > 0 || ask.isPending) {
      end.current?.scrollIntoView?.({ block: "end" });
    }
  }, [messages.length, ask.isPending]);

  function send() {
    const text = question.trim();
    if (!text || ask.isPending) return;
    ask.mutate(text, {
      // Only now, so that the question is still there after an error.
      onSuccess: (id) => {
        setQuestion("");
        if (id !== conversationId) navigate(`/workspaces/${workspaceId}/chat/${id}`);
      },
    });
  }

  if (conversation.error) {
    return <LoadError error={conversation.error} onRetry={() => conversation.refetch()} />;
  }
  return (
    <section aria-label="Conversation" className="flex min-h-[60dvh] flex-col">
      <div className="flex-1 space-y-4" aria-live="polite">
        {conversationId && conversation.isPending && <p className="text-muted">Loading…</p>}
        {!conversationId && !ask.isPending && (
          <p className="rounded-lg border border-dashed border-line p-6 text-muted">
            Ask something about the documents of this workspace. Every answer shows where it
            comes from. If the documents do not have the answer, you are told so.
          </p>
        )}
        {messages.map((message) => (
          <MessageBubble key={message.id} message={message} workspaceId={workspaceId} />
        ))}
        {ask.isPending && (
          <>
            <UserBubble text={ask.variables} />
            <Waiting />
          </>
        )}
        <div ref={end} className="scroll-mb-48" />
      </div>
      <form
        className="sticky bottom-0 mt-4 space-y-3 bg-page py-4"
        onSubmit={(event) => {
          event.preventDefault();
          send();
        }}
      >
        <ErrorMessage error={ask.error} />
        <div className="flex items-end gap-2">
          <textarea
            aria-label="Your question"
            placeholder="Your question"
            rows={2}
            maxLength={1000}
            disabled={ask.isPending}
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
            onKeyDown={(event) => {
              // While composing, Enter chooses a character, for example in Tamil.
              if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
                event.preventDefault();
                send();
              }
            }}
            className="w-full resize-y rounded-md border border-muted bg-panel px-3 py-2 disabled:opacity-60"
          />
          <Button type="submit" disabled={ask.isPending || !question.trim()}>
            Ask
          </Button>
        </div>
      </form>
    </section>
  );
}

function UserBubble({ text }: { text: string }) {
  return (
    <p className="ml-auto w-fit max-w-[85%] rounded-lg border border-line px-4 py-2 wrap-anywhere whitespace-pre-line">
      {text}
    </p>
  );
}

function MessageBubble({ message, workspaceId }: { message: Message; workspaceId: string }) {
  if (message.role === "user") return <UserBubble text={message.content} />;
  return (
    <article aria-label="Answer" className="rounded-lg border border-line bg-panel p-4">
      {message.standalone_question && (
        <p className="mb-2 text-sm wrap-anywhere text-muted">
          Understood as: {message.standalone_question}
        </p>
      )}
      {message.answered ? (
        <AnswerText text={message.content} />
      ) : (
        <p className="text-muted">{message.content}</p>
      )}
      <CitationList workspaceId={workspaceId} citations={message.citations} />
    </article>
  );
}

function Waiting() {
  const [seconds, setSeconds] = useState(0);
  useEffect(() => {
    const timer = setInterval(() => setSeconds((value) => value + 1), 1000);
    return () => clearInterval(timer);
  }, []);
  return (
    <div className="rounded-lg border border-line bg-panel p-4 text-sm text-muted">
      Reading your documents and writing the answer. This can take a minute.{" "}
      {/* Not read aloud every second. */}
      <span aria-live="off" className="font-mono">
        {seconds} s
      </span>
    </div>
  );
}
