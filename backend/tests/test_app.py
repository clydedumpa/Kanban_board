from pathlib import Path
from copy import deepcopy

from fastapi.testclient import TestClient

from app.ai import (
    OpenRouterBoardAssistantResult,
    OpenRouterConfigError,
    OpenRouterProbeResult,
    OpenRouterUpstreamError,
)
from app.main import DEMO_PASSWORD, DEMO_USERNAME, FALLBACK_STATIC_DIR, SESSION_COOKIE_NAME, create_app


def test_root_serves_fallback_scaffold_page() -> None:
    client = TestClient(create_app(frontend_dir=FALLBACK_STATIC_DIR))

    response = client.get("/")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "Hello from the FastAPI scaffold" in response.text
    assert "/api/health" in response.text


def test_healthcheck_returns_ok() -> None:
    client = TestClient(create_app(frontend_dir=FALLBACK_STATIC_DIR))

    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "kanban-backend",
    }


def test_login_session_and_logout_flow() -> None:
    client = TestClient(create_app(frontend_dir=FALLBACK_STATIC_DIR))

    login_response = client.post(
        "/api/login",
        json={"username": DEMO_USERNAME, "password": DEMO_PASSWORD},
    )
    session_response = client.get("/api/session")
    logout_response = client.post("/api/logout")
    signed_out_response = client.get("/api/session")

    assert login_response.status_code == 200
    assert login_response.json() == {
        "authenticated": True,
        "username": DEMO_USERNAME,
    }
    assert SESSION_COOKIE_NAME in login_response.headers["set-cookie"]
    assert "HttpOnly" in login_response.headers["set-cookie"]

    assert session_response.status_code == 200
    assert session_response.json() == {
        "authenticated": True,
        "username": DEMO_USERNAME,
    }

    assert logout_response.status_code == 200
    assert logout_response.json() == {
        "authenticated": False,
        "username": None,
    }
    assert SESSION_COOKIE_NAME in logout_response.headers["set-cookie"]

    assert signed_out_response.status_code == 200
    assert signed_out_response.json() == {
        "authenticated": False,
        "username": None,
    }


def test_register_session_and_login_flow_for_new_user(tmp_path: Path) -> None:
    client = TestClient(
        create_app(
            frontend_dir=FALLBACK_STATIC_DIR,
            db_path=tmp_path / "kanban.db",
        )
    )

    register_response = client.post(
        "/api/register",
        json={"username": "teammate-2", "password": "local-pass"},
    )
    session_response = client.get("/api/session")
    logout_response = client.post("/api/logout")
    login_response = client.post(
        "/api/login",
        json={"username": "teammate-2", "password": "local-pass"},
    )

    assert register_response.status_code == 200
    assert register_response.json() == {
        "authenticated": True,
        "username": "teammate-2",
    }
    assert session_response.status_code == 200
    assert session_response.json() == {
        "authenticated": True,
        "username": "teammate-2",
    }
    assert logout_response.status_code == 200
    assert login_response.status_code == 200
    assert login_response.json() == {
        "authenticated": True,
        "username": "teammate-2",
    }


def test_login_rejects_invalid_credentials() -> None:
    client = TestClient(create_app(frontend_dir=FALLBACK_STATIC_DIR))

    response = client.post(
        "/api/login",
        json={"username": "wrong", "password": "guess"},
    )

    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid credentials"}


def test_register_rejects_duplicate_usernames(tmp_path: Path) -> None:
    client = TestClient(
        create_app(
            frontend_dir=FALLBACK_STATIC_DIR,
            db_path=tmp_path / "kanban.db",
        )
    )

    first_response = client.post(
        "/api/register",
        json={"username": "planner", "password": "board-pass"},
    )
    second_response = client.post(
        "/api/register",
        json={"username": "planner", "password": "board-pass"},
    )

    assert first_response.status_code == 200
    assert second_response.status_code == 409
    assert second_response.json() == {"detail": "Username is already taken"}


def test_root_can_serve_exported_frontend_assets(tmp_path: Path) -> None:
    (tmp_path / "index.html").write_text(
        "<!doctype html><html><body><h1>Kanban Studio</h1></body></html>",
        encoding="utf-8",
    )
    asset_dir = tmp_path / "_next" / "static"
    asset_dir.mkdir(parents=True)
    (asset_dir / "app.js").write_text("console.log('frontend');", encoding="utf-8")

    client = TestClient(create_app(frontend_dir=tmp_path))

    root_response = client.get("/")
    asset_response = client.get("/_next/static/app.js")

    assert root_response.status_code == 200
    assert "Kanban Studio" in root_response.text
    assert asset_response.status_code == 200
    assert asset_response.text == "console.log('frontend');"


def test_board_routes_require_authentication(tmp_path: Path) -> None:
    client = TestClient(
        create_app(
            frontend_dir=FALLBACK_STATIC_DIR,
            db_path=tmp_path / "kanban.db",
        )
    )

    response = client.get("/api/board")

    assert response.status_code == 401
    assert response.json() == {"detail": "Authentication required"}


def test_board_crud_flow_and_database_creation(tmp_path: Path) -> None:
    db_path = tmp_path / "data" / "kanban.db"
    client = TestClient(
        create_app(
            frontend_dir=FALLBACK_STATIC_DIR,
            db_path=db_path,
        )
    )

    login_response = client.post(
        "/api/login",
        json={"username": DEMO_USERNAME, "password": DEMO_PASSWORD},
    )
    board_response = client.get("/api/board")
    renamed_response = client.patch(
        "/api/board/columns/col-backlog",
        json={"title": "Ideas"},
    )
    created_response = client.post(
        "/api/board/cards",
        json={
            "column_id": "col-backlog",
            "title": "New backend task",
            "details": "Persist this card",
        },
    )
    created_card_id = next(
        card_id
        for card_id, card in created_response.json()["cards"].items()
        if card["title"] == "New backend task"
    )
    updated_response = client.patch(
        f"/api/board/cards/{created_card_id}",
        json={"title": "Updated backend task", "details": "Updated details"},
    )
    moved_response = client.post(
        f"/api/board/cards/{created_card_id}/move",
        json={"overId": "col-review"},
    )
    deleted_response = client.delete(f"/api/board/cards/{created_card_id}")

    assert login_response.status_code == 200
    assert db_path.exists()
    assert board_response.status_code == 200
    assert len(board_response.json()["columns"]) == 6
    assert renamed_response.status_code == 200
    assert renamed_response.json()["columns"][0]["title"] == "Ideas"
    assert updated_response.status_code == 200
    assert updated_response.json()["cards"][created_card_id]["title"] == "Updated backend task"
    review_column = next(
        column
        for column in moved_response.json()["columns"]
        if column["id"] == "col-review"
    )
    assert created_card_id in review_column["cardIds"]
    assert deleted_response.status_code == 200
    assert created_card_id not in deleted_response.json()["cards"]


def test_board_routes_return_validation_errors(tmp_path: Path) -> None:
    client = TestClient(
        create_app(
            frontend_dir=FALLBACK_STATIC_DIR,
            db_path=tmp_path / "kanban.db",
        )
    )
    client.post(
        "/api/login",
        json={"username": DEMO_USERNAME, "password": DEMO_PASSWORD},
    )

    response = client.patch(
        "/api/board/columns/col-backlog",
        json={"title": "   "},
    )

    assert response.status_code == 400
    assert response.json() == {"detail": "Column title is required"}


class FakeAIClient:
    def __init__(
        self,
        *,
        result: OpenRouterProbeResult | None = None,
        error: Exception | None = None,
    ) -> None:
        self.result = result
        self.error = error
        self.prompts: list[str] = []

    def connectivity_probe(self, prompt: str) -> OpenRouterProbeResult:
        self.prompts.append(prompt)
        if self.error is not None:
            raise self.error
        if self.result is None:
            raise AssertionError("FakeAIClient needs a result or error")
        return self.result


class FakeBoardAssistantAIClient:
    def __init__(
        self,
        *,
        result: OpenRouterBoardAssistantResult | None = None,
        error: Exception | None = None,
    ) -> None:
        self.result = result
        self.error = error
        self.calls: list[dict[str, object]] = []

    def board_assistant(self, *, board, user_message, conversation_history) -> OpenRouterBoardAssistantResult:
        self.calls.append(
            {
                "board": deepcopy(board),
                "user_message": user_message,
                "conversation_history": list(conversation_history),
            }
        )
        if self.error is not None:
            raise self.error
        if self.result is None:
            raise AssertionError("FakeBoardAssistantAIClient needs a result or error")
        return self.result


def test_ai_connectivity_requires_authentication() -> None:
    client = TestClient(create_app(frontend_dir=FALLBACK_STATIC_DIR))

    response = client.post("/api/ai/connectivity", json={})

    assert response.status_code == 401
    assert response.json() == {"detail": "Authentication required"}


def test_ai_connectivity_returns_probe_result_after_login() -> None:
    fake_ai_client = FakeAIClient(
        result=OpenRouterProbeResult(
            model="openai/test-model",
            prompt="2+2",
            reply="4",
        )
    )
    client = TestClient(
        create_app(
            frontend_dir=FALLBACK_STATIC_DIR,
            ai_client=fake_ai_client,
        )
    )
    client.post(
        "/api/login",
        json={"username": DEMO_USERNAME, "password": DEMO_PASSWORD},
    )

    response = client.post("/api/ai/connectivity", json={"prompt": "2+2"})

    assert response.status_code == 200
    assert response.json() == {
        "ok": True,
        "model": "openai/test-model",
        "prompt": "2+2",
        "reply": "4",
    }
    assert fake_ai_client.prompts == ["2+2"]


def test_ai_connectivity_surfaces_missing_configuration() -> None:
    fake_ai_client = FakeAIClient(
        error=OpenRouterConfigError("Missing OPENROUTER_API_KEY"),
    )
    client = TestClient(
        create_app(
            frontend_dir=FALLBACK_STATIC_DIR,
            ai_client=fake_ai_client,
        )
    )
    client.post(
        "/api/login",
        json={"username": DEMO_USERNAME, "password": DEMO_PASSWORD},
    )

    response = client.post("/api/ai/connectivity", json={})

    assert response.status_code == 503
    assert response.json() == {"detail": "Missing OPENROUTER_API_KEY"}


def test_ai_connectivity_surfaces_upstream_failures() -> None:
    fake_ai_client = FakeAIClient(
        error=OpenRouterUpstreamError("OpenRouter timed out"),
    )
    client = TestClient(
        create_app(
            frontend_dir=FALLBACK_STATIC_DIR,
            ai_client=fake_ai_client,
        )
    )
    client.post(
        "/api/login",
        json={"username": DEMO_USERNAME, "password": DEMO_PASSWORD},
    )

    response = client.post("/api/ai/connectivity", json={})

    assert response.status_code == 502
    assert response.json() == {"detail": "OpenRouter timed out"}


def test_ai_board_assistant_can_return_noop_reply_without_mutating_board(tmp_path: Path) -> None:
    initial_client = TestClient(
        create_app(
            frontend_dir=FALLBACK_STATIC_DIR,
            db_path=tmp_path / "kanban.db",
        )
    )
    initial_client.post(
        "/api/login",
        json={"username": DEMO_USERNAME, "password": DEMO_PASSWORD},
    )
    starting_board = initial_client.get("/api/board").json()

    fake_ai_client = FakeBoardAssistantAIClient(
        result=OpenRouterBoardAssistantResult(
            model="openai/test-model",
            assistant_message="The board looks healthy already.",
            should_update_board=False,
            updated_board=starting_board,
        )
    )
    client = TestClient(
        create_app(
            frontend_dir=FALLBACK_STATIC_DIR,
            db_path=tmp_path / "kanban.db",
            ai_client=fake_ai_client,
        )
    )
    client.post(
        "/api/login",
        json={"username": DEMO_USERNAME, "password": DEMO_PASSWORD},
    )
    initial_board = client.get("/api/board").json()

    response = client.post(
        "/api/ai/board-assistant",
        json={
            "message": "Summarize the board without changing it.",
            "history": [{"role": "assistant", "content": "Ready when you are."}],
        },
    )

    assert response.status_code == 200
    assert response.json() == {
        "assistantMessage": "The board looks healthy already.",
        "board": initial_board,
        "boardUpdated": False,
        "model": "openai/test-model",
    }
    assert fake_ai_client.calls[0]["user_message"] == "Summarize the board without changing it."
    assert fake_ai_client.calls[0]["board"] == initial_board


def test_ai_board_assistant_can_persist_valid_board_update(tmp_path: Path) -> None:
    client = TestClient(
        create_app(
            frontend_dir=FALLBACK_STATIC_DIR,
            db_path=tmp_path / "kanban.db",
        )
    )
    client.post(
        "/api/login",
        json={"username": DEMO_USERNAME, "password": DEMO_PASSWORD},
    )
    current_board = client.get("/api/board").json()
    updated_board = deepcopy(current_board)
    updated_board["columns"][0]["title"] = "Ideas"

    fake_ai_client = FakeBoardAssistantAIClient(
        result=OpenRouterBoardAssistantResult(
            model="openai/test-model",
            assistant_message="I renamed Backlog to Ideas.",
            should_update_board=True,
            updated_board=updated_board,
        )
    )
    client = TestClient(
        create_app(
            frontend_dir=FALLBACK_STATIC_DIR,
            db_path=tmp_path / "kanban.db",
            ai_client=fake_ai_client,
        )
    )
    client.post(
        "/api/login",
        json={"username": DEMO_USERNAME, "password": DEMO_PASSWORD},
    )

    response = client.post(
        "/api/ai/board-assistant",
        json={"message": "Rename Backlog to Ideas."},
    )
    persisted_board = client.get("/api/board").json()

    assert response.status_code == 200
    assert response.json()["assistantMessage"] == "I renamed Backlog to Ideas."
    assert response.json()["boardUpdated"] is True
    assert response.json()["board"]["columns"][0]["title"] == "Ideas"
    assert persisted_board["columns"][0]["title"] == "Ideas"


def test_ai_board_assistant_rejects_invalid_board_update_and_preserves_existing_board(tmp_path: Path) -> None:
    client = TestClient(
        create_app(
            frontend_dir=FALLBACK_STATIC_DIR,
            db_path=tmp_path / "kanban.db",
        )
    )
    client.post(
        "/api/login",
        json={"username": DEMO_USERNAME, "password": DEMO_PASSWORD},
    )
    original_board = client.get("/api/board").json()

    invalid_board = deepcopy(original_board)
    invalid_board["columns"] = []

    fake_ai_client = FakeBoardAssistantAIClient(
        result=OpenRouterBoardAssistantResult(
            model="openai/test-model",
            assistant_message="I removed all columns.",
            should_update_board=True,
            updated_board=invalid_board,
        )
    )
    client = TestClient(
        create_app(
            frontend_dir=FALLBACK_STATIC_DIR,
            db_path=tmp_path / "kanban.db",
            ai_client=fake_ai_client,
        )
    )
    client.post(
        "/api/login",
        json={"username": DEMO_USERNAME, "password": DEMO_PASSWORD},
    )

    response = client.post(
        "/api/ai/board-assistant",
        json={"message": "Delete every column."},
    )
    persisted_board = client.get("/api/board").json()

    assert response.status_code == 502
    assert response.json()["detail"] == "Model returned invalid board update: Board must contain at least one column"
    assert persisted_board == original_board
