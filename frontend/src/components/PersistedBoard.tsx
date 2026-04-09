"use client";

import { useEffect, useRef, useState } from "react";
import {
  BoardAssistantSidebar,
  type BoardAssistantMessage,
} from "@/components/BoardAssistantSidebar";
import { KanbanBoard } from "@/components/KanbanBoard";
import {
  api,
  ApiError,
  type ConversationMessage,
} from "@/lib/api";
import {
  addCardToBoard,
  createId,
  deleteCardFromBoard,
  initialData,
  moveBoardCard,
  renameBoardColumn,
  updateCardInBoard,
  type BoardData,
} from "@/lib/kanban";

type PersistedBoardProps = {
  currentUser: string;
  isLoggingOut?: boolean;
  onLogout?: () => void;
};

export const PersistedBoard = ({
  currentUser,
  isLoggingOut = false,
  onLogout,
}: PersistedBoardProps) => {
  const [aiMessages, setAiMessages] = useState<BoardAssistantMessage[]>([
    {
      id: createId("chat"),
      role: "assistant",
      content:
        "Ask me to summarize the board, rename columns, create cards, or suggest next steps.",
      boardUpdated: false,
      model: "system",
    },
  ]);
  const [aiDraftMessage, setAiDraftMessage] = useState("");
  const [aiError, setAiError] = useState("");
  const [isSendingAiMessage, setIsSendingAiMessage] = useState(false);
  const [board, setBoard] = useState<BoardData | null>(null);
  const [isLoadingBoard, setIsLoadingBoard] = useState(true);
  const [isSyncingBoard, setIsSyncingBoard] = useState(false);
  const [boardError, setBoardError] = useState("");

  // Ref-based mutex: prevents concurrent board mutations from racing.
  // When a mutation is in-flight, further mutations are dropped until it settles.
  const isSyncingRef = useRef(false);

  const loadBoard = async () => {
    setIsLoadingBoard(true);
    setBoardError("");

    try {
      const nextBoard = await api.getBoard();
      setBoard(nextBoard);
    } catch (error) {
      if (error instanceof ApiError) {
        setBoardError(error.message);
      } else {
        setBoardError("Unable to load board.");
      }
      setBoard(null);
    } finally {
      setIsLoadingBoard(false);
    }
  };

  // Load board and restore conversation history on mount.
  useEffect(() => {
    void loadBoard();

    api.getConversation().then((saved) => {
      if (saved.length > 0) {
        setAiMessages(saved);
      }
    }).catch(() => {
      // Non-fatal: conversation history not available.
    });
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  /**
   * Run a board mutation with optimistic UI update.
   * Uses a ref-based lock to prevent overlapping mutations from racing.
   */
  const runBoardMutation = async (
    optimisticBoard: BoardData,
    request: () => Promise<BoardData>
  ) => {
    if (isSyncingRef.current) return; // drop if already syncing

    const previousBoard = board;
    isSyncingRef.current = true;
    setBoard(optimisticBoard);
    setIsSyncingBoard(true);
    setBoardError("");

    try {
      const nextBoard = await request();
      setBoard(nextBoard);
    } catch (error) {
      setBoard(previousBoard);
      if (error instanceof ApiError) {
        setBoardError(error.message);
      } else {
        setBoardError("Unable to save board changes.");
      }
    } finally {
      isSyncingRef.current = false;
      setIsSyncingBoard(false);
    }
  };

  const submitAiMessage = async (overrideMessage?: string) => {
    if (board === null) {
      return;
    }

    const message = (overrideMessage ?? aiDraftMessage).trim();
    if (!message) {
      return;
    }

    const history: ConversationMessage[] = aiMessages.map(({ role, content }) => ({
      role,
      content,
    }));
    const userMessage: BoardAssistantMessage = {
      id: createId("chat"),
      role: "user",
      content: message,
    };

    const nextMessages = [...aiMessages, userMessage];
    setAiMessages(nextMessages);
    setAiDraftMessage("");
    setAiError("");
    setIsSendingAiMessage(true);

    try {
      const response = await api.boardAssistant(message, history);
      setBoard(response.board);
      setBoardError("");

      const assistantMessage: BoardAssistantMessage = {
        id: createId("chat"),
        role: "assistant",
        content: response.assistantMessage,
        boardUpdated: response.boardUpdated,
        model: response.model,
      };
      const updatedMessages = [...nextMessages, assistantMessage];
      setAiMessages(updatedMessages);

      // Persist conversation after each exchange (best-effort).
      api.saveConversation(updatedMessages).catch(() => {});
    } catch (error) {
      if (error instanceof ApiError) {
        setAiError(error.message);
      } else {
        setAiError("Unable to complete the AI request.");
      }
    } finally {
      setIsSendingAiMessage(false);
    }
  };

  if (isLoadingBoard) {
    return (
      <KanbanBoard
        board={initialData}
        boardError=""
        currentUser={currentUser}
        isLoadingBoard
        isLoggingOut={isLoggingOut}
        isSyncingBoard={false}
        onAddCard={async () => {}}
        onDeleteCard={async () => {}}
        onEditCard={async () => {}}
        onLogout={onLogout}
        onMoveCard={async () => {}}
        onRenameColumn={async () => {}}
        onRetryLoad={loadBoard}
      />
    );
  }

  if (board === null) {
    return (
      <KanbanBoard
        board={initialData}
        boardError={boardError}
        currentUser={currentUser}
        isLoadingBoard={false}
        isLoggingOut={isLoggingOut}
        isSyncingBoard={false}
        onAddCard={async () => {}}
        onDeleteCard={async () => {}}
        onEditCard={async () => {}}
        onLogout={onLogout}
        onMoveCard={async () => {}}
        onRenameColumn={async () => {}}
        onRetryLoad={loadBoard}
      />
    );
  }

  return (
    <KanbanBoard
      board={board}
      boardError={boardError}
      currentUser={currentUser}
      isLoadingBoard={false}
      isLoggingOut={isLoggingOut}
      isSyncingBoard={isSyncingBoard}
      onAddCard={async (columnId, title, details) => {
        await runBoardMutation(
          addCardToBoard(board, columnId, title, details),
          () => api.createCard(columnId, title, details)
        );
      }}
      onDeleteCard={async (columnId, cardId) => {
        await runBoardMutation(
          deleteCardFromBoard(board, columnId, cardId),
          () => api.deleteCard(cardId)
        );
      }}
      onEditCard={async (cardId, title, details) => {
        await runBoardMutation(
          updateCardInBoard(board, cardId, title, details),
          () => api.updateCard(cardId, title, details)
        );
      }}
      onLogout={onLogout}
      onMoveCard={async (activeId, overId) => {
        await runBoardMutation(moveBoardCard(board, activeId, overId), () =>
          api.moveCard(activeId, overId)
        );
      }}
      onRenameColumn={async (columnId, title) => {
        await runBoardMutation(renameBoardColumn(board, columnId, title), () =>
          api.renameColumn(columnId, title)
        );
      }}
      onRetryLoad={loadBoard}
      sidebar={
        <BoardAssistantSidebar
          draftMessage={aiDraftMessage}
          errorMessage={aiError}
          isSubmitting={isSendingAiMessage}
          messages={aiMessages}
          onDraftChange={setAiDraftMessage}
          onSubmit={() => submitAiMessage()}
          onUseSuggestion={(prompt) => setAiDraftMessage(prompt)}
        />
      }
    />
  );
};
