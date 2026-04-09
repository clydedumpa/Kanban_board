from pathlib import Path

from app.store import DemoCredentials, KanbanStore, ValidationError


def create_store(db_path: Path) -> KanbanStore:
    return KanbanStore(
        db_path=db_path,
        demo_credentials=DemoCredentials(username="user", password="password"),
    )


def test_initialize_creates_database_and_seeds_demo_board(tmp_path: Path) -> None:
    db_path = tmp_path / "data" / "kanban.db"
    store = create_store(db_path)

    store.initialize()
    board = store.get_board_for_username("user")

    assert db_path.exists()
    assert len(board["columns"]) == 6
    assert board["columns"][0]["title"] == "Backlog"
    assert "card-1" in board["cards"]
    assert "col-ready" in {column["id"] for column in board["columns"]}
    assert "card-9" in board["cards"]


def test_store_mutations_persist_board_changes(tmp_path: Path) -> None:
    db_path = tmp_path / "data" / "kanban.db"
    store = create_store(db_path)

    renamed_board = store.rename_column("user", "col-backlog", "Ideas")
    created_board = store.create_card("user", "col-backlog", "New task", "Document flow")
    created_card_id = next(
        card_id
        for card_id, card in created_board["cards"].items()
        if card["title"] == "New task"
    )
    updated_board = store.update_card(
        "user",
        created_card_id,
        "Updated task",
        "Refined details",
    )
    moved_board = store.move_card("user", created_card_id, "col-review")
    deleted_board = store.delete_card("user", created_card_id)
    persisted_board = store.get_board_for_username("user")

    assert renamed_board["columns"][0]["title"] == "Ideas"
    assert updated_board["cards"][created_card_id]["title"] == "Updated task"
    review_column = next(
        column for column in moved_board["columns"] if column["id"] == "col-review"
    )
    assert created_card_id in review_column["cardIds"]
    assert created_card_id not in deleted_board["cards"]
    assert created_card_id not in persisted_board["cards"]


def test_store_rejects_invalid_titles(tmp_path: Path) -> None:
    store = create_store(tmp_path / "kanban.db")

    try:
        store.rename_column("user", "col-backlog", "   ")
    except ValidationError as error:
        assert str(error) == "Column title is required"
    else:
        raise AssertionError("Expected ValidationError for blank column title")


def test_store_can_create_and_authenticate_a_new_user(tmp_path: Path) -> None:
    store = create_store(tmp_path / "data" / "kanban.db")

    username = store.create_user("teammate-1", "sprint-pass")
    board = store.get_board_for_username(username)

    assert username == "teammate-1"
    assert store.authenticate_user("teammate-1", "sprint-pass") is True
    assert store.authenticate_user("teammate-1", "wrong-pass") is False
    assert len(board["columns"]) == 6


def test_store_upgrades_existing_boards_with_the_new_column(tmp_path: Path) -> None:
    store = create_store(tmp_path / "data" / "kanban.db")
    store.initialize()
    board = store.get_board_for_username("user")
    board["columns"] = [
        column for column in board["columns"] if column["id"] != "col-ready"
    ]
    board["cards"].pop("card-9", None)
    store.replace_board("user", board)

    upgraded_board = store.get_board_for_username("user")

    assert any(column["id"] == "col-ready" for column in upgraded_board["columns"])
    assert "card-9" in upgraded_board["cards"]
