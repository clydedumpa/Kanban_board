import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {
  BoardAssistantSidebar,
  type BoardAssistantMessage,
} from "@/components/BoardAssistantSidebar";

const messages: BoardAssistantMessage[] = [
  {
    id: "msg-1",
    role: "assistant",
    content: "Ask me to rename a column or summarize the board.",
    boardUpdated: false,
    model: "system",
  },
  {
    id: "msg-2",
    role: "user",
    content: "Rename Backlog to Ideas.",
  },
];

describe("BoardAssistantSidebar", () => {
  it("renders chat history, pending state, and errors", () => {
    render(
      <BoardAssistantSidebar
        draftMessage="Draft request"
        errorMessage="Provider returned error"
        isSubmitting
        messages={messages}
        onDraftChange={() => {}}
        onSubmit={() => {}}
        onUseSuggestion={() => {}}
      />
    );

    expect(screen.getByTestId("ai-sidebar")).toBeInTheDocument();
    expect(screen.getByText("Ask me to rename a column or summarize the board.")).toBeInTheDocument();
    expect(screen.getByText("Rename Backlog to Ideas.")).toBeInTheDocument();
    expect(
      screen.getByText(/thinking through the request and checking whether the board should change/i)
    ).toBeInTheDocument();
    expect(screen.getByText("Provider returned error")).toBeInTheDocument();
  });

  it("submits the draft and lets suggestion chips update the prompt", async () => {
    const handleSubmit = vi.fn();
    const handleDraftChange = vi.fn();
    const handleUseSuggestion = vi.fn();

    render(
      <BoardAssistantSidebar
        draftMessage="Rename Backlog to Ideas."
        messages={messages}
        onDraftChange={handleDraftChange}
        onSubmit={handleSubmit}
        onUseSuggestion={handleUseSuggestion}
      />
    );

    await userEvent.click(screen.getByRole("button", { name: /send to ai/i }));
    expect(handleSubmit).toHaveBeenCalledTimes(1);

    await userEvent.click(
      screen.getByRole("button", { name: /summarize the board and flag the riskiest item/i })
    );
    expect(handleUseSuggestion).toHaveBeenCalledWith(
      "Summarize the board and flag the riskiest item."
    );
  });
});
