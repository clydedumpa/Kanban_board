"use client";

import type { FormEvent } from "react";

export type BoardAssistantMessage = {
  id: string;
  role: "user" | "assistant";
  content: string;
  boardUpdated?: boolean;
  model?: string;
};

type BoardAssistantSidebarProps = {
  draftMessage: string;
  errorMessage?: string;
  isSubmitting?: boolean;
  messages: BoardAssistantMessage[];
  onDraftChange: (value: string) => void;
  onSubmit: () => Promise<void> | void;
  onUseSuggestion: (prompt: string) => void;
};

const quickPrompts = [
  "Summarize the board and flag the riskiest item.",
  "Rename Backlog to Ideas and explain the change.",
  "Add a review card for cross-browser QA.",
];

export const BoardAssistantSidebar = ({
  draftMessage,
  errorMessage = "",
  isSubmitting = false,
  messages,
  onDraftChange,
  onSubmit,
  onUseSuggestion,
}: BoardAssistantSidebarProps) => {
  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    void onSubmit();
  };

  return (
    <aside
      className="rounded-[32px] border border-[var(--stroke)] bg-white/88 p-6 shadow-[var(--shadow)] backdrop-blur"
      data-testid="ai-sidebar"
    >
      <div className="flex items-start justify-between gap-4">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.3em] text-[var(--secondary-purple)]">
            Board Assistant
          </p>
          <h2 className="mt-3 font-display text-2xl font-semibold text-[var(--navy-dark)]">
            Ask the AI to inspect or update the board
          </h2>
        </div>
        <span className="rounded-full border border-[var(--stroke)] bg-[var(--surface)] px-3 py-2 text-[10px] font-semibold uppercase tracking-[0.2em] text-[var(--gray-text)]">
          Live
        </span>
      </div>

      <p className="mt-4 text-sm leading-6 text-[var(--gray-text)]">
        Use plain language. The backend validates any AI-proposed board changes before
        saving them.
      </p>

      <div className="mt-5 flex flex-wrap gap-2">
        {quickPrompts.map((prompt) => (
          <button
            key={prompt}
            className="rounded-full border border-[var(--stroke)] bg-[var(--surface)] px-3 py-2 text-xs font-semibold text-[var(--navy-dark)] transition hover:border-[var(--primary-blue)] hover:text-[var(--primary-blue)]"
            onClick={() => onUseSuggestion(prompt)}
            type="button"
          >
            {prompt}
          </button>
        ))}
      </div>

      <div className="mt-6 flex max-h-[420px] min-h-[280px] flex-col gap-3 overflow-y-auto rounded-3xl border border-[var(--stroke)] bg-[var(--surface-strong)] p-4">
        {messages.map((message) => (
          <article
            key={message.id}
            className={
              message.role === "assistant"
                ? "max-w-[92%] rounded-[24px] rounded-tl-md border border-[var(--stroke)] bg-white px-4 py-3"
                : "ml-auto max-w-[92%] rounded-[24px] rounded-tr-md bg-[var(--primary-blue)] px-4 py-3 text-white"
            }
            data-testid={`ai-message-${message.role}`}
          >
            <div className="flex items-center justify-between gap-3">
              <p
                className={
                  message.role === "assistant"
                    ? "text-[10px] font-semibold uppercase tracking-[0.22em] text-[var(--gray-text)]"
                    : "text-[10px] font-semibold uppercase tracking-[0.22em] text-white/70"
                }
              >
                {message.role === "assistant" ? "Assistant" : "You"}
              </p>
              {message.role === "assistant" && message.model ? (
                <span className="text-[10px] font-semibold uppercase tracking-[0.18em] text-[var(--gray-text)]">
                  {message.model}
                </span>
              ) : null}
            </div>
            <p className="mt-2 whitespace-pre-wrap text-sm leading-6">{message.content}</p>
            {message.role === "assistant" ? (
              <div className="mt-3 flex flex-wrap gap-2">
                <span className="rounded-full border border-[var(--stroke)] bg-[var(--surface)] px-2 py-1 text-[10px] font-semibold uppercase tracking-[0.18em] text-[var(--gray-text)]">
                  {message.boardUpdated ? "Board updated" : "No board changes"}
                </span>
              </div>
            ) : null}
          </article>
        ))}
        {isSubmitting ? (
          <article className="max-w-[92%] rounded-[24px] rounded-tl-md border border-[var(--stroke)] bg-white px-4 py-3">
            <p className="text-[10px] font-semibold uppercase tracking-[0.22em] text-[var(--gray-text)]">
              Assistant
            </p>
            <p className="mt-2 text-sm leading-6 text-[var(--gray-text)]">
              Thinking through the request and checking whether the board should change...
            </p>
          </article>
        ) : null}
      </div>

      {errorMessage ? (
        <p className="mt-4 rounded-2xl border border-[rgba(117,57,145,0.18)] bg-[rgba(117,57,145,0.08)] px-4 py-3 text-sm text-[var(--secondary-purple)]">
          {errorMessage}
        </p>
      ) : null}

      <form className="mt-5 space-y-3" onSubmit={handleSubmit}>
        <label className="block">
          <span className="text-xs font-semibold uppercase tracking-[0.2em] text-[var(--gray-text)]">
            Ask the AI
          </span>
          <textarea
            aria-label="Ask the AI"
            className="mt-2 min-h-[120px] w-full rounded-3xl border border-[var(--stroke)] bg-[var(--surface)] px-4 py-4 text-sm leading-6 text-[var(--navy-dark)] outline-none transition focus:border-[var(--primary-blue)]"
            onChange={(event) => onDraftChange(event.target.value)}
            placeholder="Try: Rename Discovery to Research, then add a review card for QA."
            value={draftMessage}
          />
        </label>
        <button
          className="w-full rounded-full bg-[var(--secondary-purple)] px-5 py-3 text-sm font-semibold uppercase tracking-[0.18em] text-white transition hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-70"
          disabled={isSubmitting || !draftMessage.trim()}
          type="submit"
        >
          {isSubmitting ? "Working..." : "Send to AI"}
        </button>
      </form>
    </aside>
  );
};
