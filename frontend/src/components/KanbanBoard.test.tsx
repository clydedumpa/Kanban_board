import { useState } from "react";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { KanbanBoard } from "@/components/KanbanBoard";
import {
  addCardToBoard,
  deleteCardFromBoard,
  initialData,
  moveBoardCard,
  renameBoardColumn,
  type BoardData,
} from "@/lib/kanban";

const getFirstColumn = () => screen.getAllByTestId(/column-/i)[0];

const KanbanBoardHarness = () => {
  const [board, setBoard] = useState<BoardData>(initialData);

  return (
    <KanbanBoard
      board={board}
      onAddCard={async (columnId, title, details) => {
        setBoard((prev) => addCardToBoard(prev, columnId, title, details));
      }}
      onDeleteCard={async (columnId, cardId) => {
        setBoard((prev) => deleteCardFromBoard(prev, columnId, cardId));
      }}
      onMoveCard={async (activeId, overId) => {
        setBoard((prev) => moveBoardCard(prev, activeId, overId));
      }}
      onRenameColumn={async (columnId, title) => {
        setBoard((prev) => renameBoardColumn(prev, columnId, title));
      }}
    />
  );
};

describe("KanbanBoard", () => {
  it("renders six columns", () => {
    render(<KanbanBoardHarness />);
    expect(screen.getAllByTestId(/column-/i)).toHaveLength(6);
  });

  it("renames a column", async () => {
    render(<KanbanBoardHarness />);
    const column = getFirstColumn();
    const input = within(column).getByLabelText("Column title");
    await userEvent.clear(input);
    await userEvent.type(input, "New Name");
    await userEvent.click(within(column).getByRole("button", { name: /save/i }));
    expect(input).toHaveValue("New Name");
  });

  it("adds and removes a card", async () => {
    render(<KanbanBoardHarness />);
    const column = getFirstColumn();
    const addButton = within(column).getByRole("button", {
      name: /add a card/i,
    });
    await userEvent.click(addButton);

    const titleInput = within(column).getByPlaceholderText(/card title/i);
    await userEvent.type(titleInput, "New card");
    const detailsInput = within(column).getByPlaceholderText(/details/i);
    await userEvent.type(detailsInput, "Notes");

    await userEvent.click(within(column).getByRole("button", { name: /add card/i }));

    expect(within(column).getByText("New card")).toBeInTheDocument();

    const deleteButton = within(column).getByRole("button", {
      name: /delete new card/i,
    });
    await userEvent.click(deleteButton);

    expect(within(column).queryByText("New card")).not.toBeInTheDocument();
  });
});
