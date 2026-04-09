import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { PersistedBoard } from "@/components/PersistedBoard";
import type { BoardData } from "@/lib/kanban";
import type { ReactNode } from "react";

vi.mock("@/components/KanbanBoard", () => ({
  KanbanBoard: ({
    board,
    boardError,
    isLoadingBoard,
    isSyncingBoard,
    onAddCard,
    onRenameColumn,
    onRetryLoad,
    sidebar,
  }: {
    board: BoardData;
    boardError?: string;
    isLoadingBoard?: boolean;
    isSyncingBoard?: boolean;
    onAddCard: (columnId: string, title: string, details: string) => Promise<void>;
    onRenameColumn: (columnId: string, title: string) => Promise<void>;
    onRetryLoad?: () => Promise<void> | void;
    sidebar?: ReactNode;
  }) => (
    <div>
      <h1>Kanban Studio</h1>
      <p>{isLoadingBoard ? "loading" : "ready"}</p>
      <p>{isSyncingBoard ? "syncing" : "idle"}</p>
      <p>{board.columns[0]?.title}</p>
      <p>{boardError}</p>
      <button onClick={() => void onRenameColumn("col-backlog", "Ideas")} type="button">
        Rename
      </button>
      <button
        onClick={() => void onAddCard("col-backlog", "Persisted card", "Saved")}
        type="button"
      >
        Add
      </button>
      <button onClick={() => void onRetryLoad?.()} type="button">
        Retry
      </button>
      <p>{Object.values(board.cards).map((card) => card.title).join(",")}</p>
      {sidebar}
    </div>
  ),
}));

const boardResponse: BoardData = {
  columns: [
    { id: "col-backlog", title: "Backlog", cardIds: ["card-1"] },
    { id: "col-discovery", title: "Discovery", cardIds: [] },
    { id: "col-progress", title: "In Progress", cardIds: [] },
    { id: "col-review", title: "Review", cardIds: [] },
    { id: "col-ready", title: "Ready to Ship", cardIds: [] },
    { id: "col-done", title: "Done", cardIds: [] },
  ],
  cards: {
    "card-1": {
      id: "card-1",
      title: "Seed card",
      details: "Seed details",
    },
  },
};

const renamedBoard: BoardData = {
  ...boardResponse,
  columns: boardResponse.columns.map((column) =>
    column.id === "col-backlog" ? { ...column, title: "Ideas" } : column
  ),
};

const createdBoard: BoardData = {
  columns: [
    { id: "col-backlog", title: "Backlog", cardIds: ["card-1", "card-new"] },
    { id: "col-discovery", title: "Discovery", cardIds: [] },
    { id: "col-progress", title: "In Progress", cardIds: [] },
    { id: "col-review", title: "Review", cardIds: [] },
    { id: "col-ready", title: "Ready to Ship", cardIds: [] },
    { id: "col-done", title: "Done", cardIds: [] },
  ],
  cards: {
    ...boardResponse.cards,
    "card-new": {
      id: "card-new",
      title: "Persisted card",
      details: "Saved",
    },
  },
};

const aiRenamedBoard: BoardData = {
  ...boardResponse,
  columns: boardResponse.columns.map((column) =>
    column.id === "col-backlog" ? { ...column, title: "Ideas from AI" } : column
  ),
};

const jsonResponse = (body: unknown, ok = true, status = 200) =>
  Promise.resolve({
    ok,
    status,
    headers: new Headers({ "Content-Type": "application/json" }),
    json: async () => body,
  } as Response);

// Empty conversation response (new endpoint called on mount)
const emptyConversation = { messages: [] };

describe("PersistedBoard", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("loads the board from the backend", async () => {
    vi.stubGlobal("fetch", vi.fn(() => jsonResponse(boardResponse)));

    render(<PersistedBoard currentUser="user" />);

    expect(await screen.findByText("Backlog")).toBeInTheDocument();
    expect(screen.getByText("Seed card")).toBeInTheDocument();
  });

  it("persists board mutations through the backend", async () => {
    // Mount calls: (1) GET /api/board, (2) GET /api/conversation
    // Rename calls: (3) PATCH /api/board/columns/col-backlog
    // Add calls:    (4) POST /api/board/cards
    const fetchMock = vi
      .fn()
      .mockImplementationOnce(() => jsonResponse(boardResponse))
      .mockImplementationOnce(() => jsonResponse(emptyConversation))
      .mockImplementationOnce(() => jsonResponse(renamedBoard))
      .mockImplementationOnce(() => jsonResponse(createdBoard));

    vi.stubGlobal("fetch", fetchMock);

    render(<PersistedBoard currentUser="user" />);

    await screen.findByText("Backlog");
    await userEvent.click(screen.getByRole("button", { name: "Rename" }));
    await waitFor(() => {
      expect(screen.getByText("Ideas")).toBeInTheDocument();
    });
    await userEvent.click(screen.getByRole("button", { name: "Add" }));

    await waitFor(() => {
      expect(screen.getByText(/Persisted card/)).toBeInTheDocument();
    });
    expect(fetchMock).toHaveBeenNthCalledWith(
      1,
      "/api/board",
      expect.objectContaining({ method: "GET" })
    );
    expect(fetchMock).toHaveBeenNthCalledWith(
      3,
      "/api/board/columns/col-backlog",
      expect.objectContaining({ method: "PATCH" })
    );
    expect(fetchMock).toHaveBeenNthCalledWith(
      4,
      "/api/board/cards",
      expect.objectContaining({ method: "POST" })
    );
  });

  it("sends AI prompts to the backend and refreshes the board from the response", async () => {
    // Mount calls: (1) GET /api/board, (2) GET /api/conversation
    // AI call:     (3) POST /api/ai/board-assistant
    // Save call:   (4) POST /api/conversation  (best-effort save after AI reply)
    const fetchMock = vi
      .fn()
      .mockImplementationOnce(() => jsonResponse(boardResponse))
      .mockImplementationOnce(() => jsonResponse(emptyConversation))
      .mockImplementationOnce(() =>
        jsonResponse({
          assistantMessage: "I renamed Backlog to Ideas from AI.",
          board: aiRenamedBoard,
          boardUpdated: true,
          model: "openrouter/free",
        })
      )
      .mockImplementationOnce(() => jsonResponse({ ok: true }));

    vi.stubGlobal("fetch", fetchMock);

    render(<PersistedBoard currentUser="user" />);

    await screen.findByText("Backlog");
    await userEvent.type(screen.getByLabelText("Ask the AI"), "Rename Backlog to Ideas from AI.");
    await userEvent.click(screen.getByRole("button", { name: /send to ai/i }));

    await waitFor(() => {
      expect(screen.getByText("Ideas from AI")).toBeInTheDocument();
    });

    const assistantMessages = screen.getAllByTestId("ai-message-assistant");
    expect(
      within(assistantMessages[assistantMessages.length - 1]).getByText(
        "I renamed Backlog to Ideas from AI."
      )
    ).toBeInTheDocument();

    expect(fetchMock).toHaveBeenNthCalledWith(
      3,
      "/api/ai/board-assistant",
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({
          message: "Rename Backlog to Ideas from AI.",
          history: [
            {
              role: "assistant",
              content:
                "Ask me to summarize the board, rename columns, create cards, or suggest next steps.",
            },
          ],
        }),
      })
    );
  });
});
