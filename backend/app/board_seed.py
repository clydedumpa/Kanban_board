from copy import deepcopy
from typing import Any

INITIAL_BOARD_DATA: dict[str, Any] = {
    "columns": [
        {"id": "col-backlog", "title": "Backlog", "cardIds": ["card-1", "card-2"]},
        {"id": "col-discovery", "title": "Discovery", "cardIds": ["card-3"]},
        {
            "id": "col-progress",
            "title": "In Progress",
            "cardIds": ["card-4", "card-5"],
        },
        {"id": "col-review", "title": "Review", "cardIds": ["card-6"]},
        {"id": "col-ready", "title": "Ready to Ship", "cardIds": ["card-9"]},
        {"id": "col-done", "title": "Done", "cardIds": ["card-7", "card-8"]},
    ],
    "cards": {
        "card-1": {
            "id": "card-1",
            "title": "Align roadmap themes",
            "details": "Draft quarterly themes with impact statements and metrics.",
        },
        "card-2": {
            "id": "card-2",
            "title": "Gather customer signals",
            "details": "Review support tags, sales notes, and churn feedback.",
        },
        "card-3": {
            "id": "card-3",
            "title": "Prototype analytics view",
            "details": "Sketch initial dashboard layout and key drill-downs.",
        },
        "card-4": {
            "id": "card-4",
            "title": "Refine status language",
            "details": "Standardize column labels and tone across the board.",
        },
        "card-5": {
            "id": "card-5",
            "title": "Design card layout",
            "details": "Add hierarchy and spacing for scanning dense lists.",
        },
        "card-6": {
            "id": "card-6",
            "title": "QA micro-interactions",
            "details": "Verify hover, focus, and loading states.",
        },
        "card-7": {
            "id": "card-7",
            "title": "Ship marketing page",
            "details": "Final copy approved and asset pack delivered.",
        },
        "card-8": {
            "id": "card-8",
            "title": "Close onboarding sprint",
            "details": "Document release notes and share internally.",
        },
        "card-9": {
            "id": "card-9",
            "title": "Prepare launch checklist",
            "details": "Confirm release notes, rollback steps, and owner handoff.",
        },
    },
}


def initial_board_data() -> dict[str, Any]:
    return deepcopy(INITIAL_BOARD_DATA)


def upgrade_board_data(board: dict[str, Any]) -> dict[str, Any]:
    next_board = deepcopy(board)
    existing_columns = {
        column.get("id")
        for column in next_board.get("columns", [])
        if isinstance(column, dict)
    }
    cards = next_board.setdefault("cards", {})

    for card_id, card in INITIAL_BOARD_DATA["cards"].items():
        if card_id not in cards:
            cards[card_id] = deepcopy(card)

    for column in INITIAL_BOARD_DATA["columns"]:
        if column["id"] not in existing_columns:
            next_board.setdefault("columns", []).append(deepcopy(column))

    return next_board
