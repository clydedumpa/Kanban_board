import json
from pathlib import Path
from urllib import error

from app.ai import (
    ConversationTurn,
    DEFAULT_CONNECTIVITY_PROMPT,
    OpenRouterClient,
    OpenRouterBoardAssistantResult,
    OpenRouterConfigError,
    OpenRouterUpstreamError,
)
from app.config import OpenRouterSettings, load_openrouter_settings
from app.board_seed import initial_board_data


class FakeResponse:
    def __init__(self, payload: dict[str, object]) -> None:
        self._payload = payload

    def read(self) -> bytes:
        return json.dumps(self._payload).encode("utf-8")

    def close(self) -> None:
        return None

    def __enter__(self) -> "FakeResponse":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        return None


def test_load_openrouter_settings_reads_project_env_file(tmp_path: Path, monkeypatch) -> None:
    env_path = tmp_path / ".env"
    env_path.write_text(
        "\n".join(
            [
                "OPENROUTER_API_KEY=test-key",
                "OPENROUTER_MODEL=test/model",
                "OPENROUTER_SITE_URL=https://example.com",
                "OPENROUTER_APP_NAME=Kanban Test",
                "OPENROUTER_TIMEOUT_SECONDS=12.5",
            ]
        ),
        encoding="utf-8",
    )
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("OPENROUTER_MODEL", raising=False)

    settings = load_openrouter_settings(env_path=env_path)

    assert settings.api_key == "test-key"
    assert settings.model == "test/model"
    assert settings.site_url == "https://example.com"
    assert settings.app_name == "Kanban Test"
    assert settings.timeout_seconds == 12.5


def test_openrouter_client_builds_expected_request() -> None:
    captured: dict[str, object] = {}
    settings = OpenRouterSettings(
        api_key="secret-key",
        model="openai/test-model",
        base_url="https://openrouter.test/api/v1",
        app_name="Kanban Studio",
        site_url="https://kanban.test",
        timeout_seconds=17.0,
    )

    def fake_opener(api_request, timeout: float) -> FakeResponse:
        captured["url"] = api_request.full_url
        captured["method"] = api_request.get_method()
        captured["headers"] = dict(api_request.header_items())
        captured["body"] = json.loads(api_request.data.decode("utf-8"))
        captured["timeout"] = timeout
        return FakeResponse({"choices": [{"message": {"content": "4"}}]})

    client = OpenRouterClient(settings=settings, opener=fake_opener)

    result = client.connectivity_probe()

    assert result.reply == "4"
    assert result.prompt == DEFAULT_CONNECTIVITY_PROMPT
    assert captured["url"] == "https://openrouter.test/api/v1/chat/completions"
    assert captured["method"] == "POST"
    assert captured["timeout"] == 17.0
    assert captured["headers"] == {
        "Authorization": "Bearer secret-key",
        "Content-type": "application/json",
        "X-title": "Kanban Studio",
        "Http-referer": "https://kanban.test",
    }
    assert captured["body"] == {
        "model": "openai/test-model",
        "messages": [{"role": "user", "content": DEFAULT_CONNECTIVITY_PROMPT}],
        "temperature": 0,
    }


def test_openrouter_client_rejects_missing_key() -> None:
    settings = OpenRouterSettings(
        api_key=None,
        model="openai/test-model",
        base_url="https://openrouter.test/api/v1",
        app_name="Kanban Studio",
        site_url=None,
        timeout_seconds=30.0,
    )
    client = OpenRouterClient(settings=settings)

    try:
        client.connectivity_probe("2+2")
    except OpenRouterConfigError as error_message:
        assert "OPENROUTER_API_KEY" in str(error_message)
    else:
        raise AssertionError("Expected OpenRouterConfigError")


def test_openrouter_client_surfaces_upstream_error_message() -> None:
    settings = OpenRouterSettings(
        api_key="secret-key",
        model="openai/test-model",
        base_url="https://openrouter.test/api/v1",
        app_name="Kanban Studio",
        site_url=None,
        timeout_seconds=30.0,
    )

    def fake_opener(api_request, timeout: float) -> FakeResponse:
        raise error.HTTPError(
            api_request.full_url,
            401,
            "Unauthorized",
            hdrs=None,
            fp=FakeResponse({"error": {"message": "Bad API key"}}),
        )

    client = OpenRouterClient(settings=settings, opener=fake_opener)

    try:
        client.connectivity_probe("2+2")
    except OpenRouterUpstreamError as error_message:
        assert str(error_message) == "Bad API key"
    else:
        raise AssertionError("Expected OpenRouterUpstreamError")


def test_openrouter_board_assistant_builds_structured_request_and_parses_response() -> None:
    captured: dict[str, object] = {}
    settings = OpenRouterSettings(
        api_key="secret-key",
        model="openai/test-model",
        base_url="https://openrouter.test/api/v1",
        app_name="Kanban Studio",
        site_url=None,
        timeout_seconds=30.0,
    )
    board = initial_board_data()
    updated_board = initial_board_data()
    updated_board["columns"][0]["title"] = "Ideas"

    def fake_opener(api_request, timeout: float) -> FakeResponse:
        captured["body"] = json.loads(api_request.data.decode("utf-8"))
        return FakeResponse(
            {
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {
                                    "assistantMessage": "I renamed Backlog to Ideas.",
                                    "shouldUpdateBoard": True,
                                    "updatedBoard": updated_board,
                                }
                            )
                        }
                    }
                ]
            }
        )

    client = OpenRouterClient(settings=settings, opener=fake_opener)

    result = client.board_assistant(
        board=board,
        user_message="Rename Backlog to Ideas.",
        conversation_history=[
            ConversationTurn(role="assistant", content="I can help with the board."),
            ConversationTurn(role="user", content="Please make the backlog clearer."),
        ],
    )

    body = captured["body"]
    assert isinstance(body, dict)
    assert body["provider"] == {"require_parameters": True}
    assert body["response_format"]["type"] == "json_schema"
    assert body["response_format"]["json_schema"]["name"] == "kanban_board_assistant_response"
    assert body["messages"][0]["role"] == "system"
    assert body["messages"][1]["role"] == "assistant"
    assert body["messages"][2]["role"] == "user"
    assert "Current board JSON:" in body["messages"][3]["content"]
    assert "Latest user request:" in body["messages"][3]["content"]
    assert result == OpenRouterBoardAssistantResult(
        model="openai/test-model",
        assistant_message="I renamed Backlog to Ideas.",
        should_update_board=True,
        updated_board=updated_board,
    )


def test_openrouter_board_assistant_rejects_invalid_structured_output() -> None:
    settings = OpenRouterSettings(
        api_key="secret-key",
        model="openai/test-model",
        base_url="https://openrouter.test/api/v1",
        app_name="Kanban Studio",
        site_url=None,
        timeout_seconds=30.0,
    )

    def fake_opener(api_request, timeout: float) -> FakeResponse:
        return FakeResponse(
            {
                "choices": [
                    {
                        "message": {
                            "content": '{"assistantMessage":"Done","shouldUpdateBoard":true,"updatedBoard":null}'
                        }
                    }
                ]
            }
        )

    client = OpenRouterClient(settings=settings, opener=fake_opener)

    try:
        client.board_assistant(
            board=initial_board_data(),
            user_message="Rename a column.",
        )
    except OpenRouterUpstreamError as error_message:
        assert "missing a valid updatedBoard object" in str(error_message)
    else:
        raise AssertionError("Expected OpenRouterUpstreamError")
