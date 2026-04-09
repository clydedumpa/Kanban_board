from __future__ import annotations

import json
from copy import deepcopy
from dataclasses import dataclass
from typing import Any, Iterable
from urllib import error, request

# Rough character budget for the board JSON portion of the prompt.
# ~4 chars ≈ 1 token; 80 000 chars ≈ 20 000 tokens which leaves ample headroom
# for system prompt, history, and model response in most 128 K-context models.
_MAX_BOARD_PROMPT_CHARS = 80_000
_CARD_DETAIL_TRUNCATION_LENGTH = 120

from app.config import OpenRouterSettings

DEFAULT_CONNECTIVITY_PROMPT = "What is 2+2? Reply with only the answer."
MAX_HISTORY_ITEMS = 8
BOARD_ASSISTANT_SCHEMA_NAME = "kanban_board_assistant_response"
BOARD_ASSISTANT_SYSTEM_PROMPT = """
You are the backend AI assistant for a Kanban board application.

Return JSON that matches the provided schema exactly.
Use `assistantMessage` for the user-facing reply.
Use `shouldUpdateBoard` and `updatedBoard` to describe board changes.

Rules:
- Only update the board when the user's request clearly asks for a board change.
- If no board change is needed, set `shouldUpdateBoard` to false and return the current board unchanged in `updatedBoard`.
- If a board change is needed, return the full replacement board in `updatedBoard`.
- Keep existing ids stable whenever possible.
- New columns and cards must have non-empty unique ids.
- Never return partial board patches.
""".strip()


class OpenRouterError(Exception):
    pass


class OpenRouterConfigError(OpenRouterError):
    pass


class OpenRouterUpstreamError(OpenRouterError):
    pass


@dataclass(slots=True, frozen=True)
class OpenRouterProbeResult:
    model: str
    prompt: str
    reply: str


@dataclass(slots=True, frozen=True)
class ConversationTurn:
    role: str
    content: str


@dataclass(slots=True, frozen=True)
class OpenRouterBoardAssistantResult:
    model: str
    assistant_message: str
    should_update_board: bool
    updated_board: dict[str, Any]


class OpenRouterClient:
    def __init__(
        self,
        settings: OpenRouterSettings,
        opener: Any | None = None,
    ) -> None:
        self.settings = settings
        self._opener = opener or request.urlopen

    def connectivity_probe(self, prompt: str = DEFAULT_CONNECTIVITY_PROMPT) -> OpenRouterProbeResult:
        cleaned_prompt = prompt.strip() or DEFAULT_CONNECTIVITY_PROMPT
        response_payload = self._create_chat_completion(
            {
                "model": self.settings.model,
                "messages": [
                    {
                        "role": "user",
                        "content": cleaned_prompt,
                    }
                ],
                "temperature": 0,
            }
        )

        reply = _extract_reply_text(response_payload)
        return OpenRouterProbeResult(
            model=self.settings.model,
            prompt=cleaned_prompt,
            reply=reply,
        )

    def board_assistant(
        self,
        *,
        board: dict[str, Any],
        user_message: str,
        conversation_history: Iterable[ConversationTurn] = (),
    ) -> OpenRouterBoardAssistantResult:
        cleaned_message = user_message.strip()
        if not cleaned_message:
            raise OpenRouterUpstreamError("Board assistant request message is required.")

        messages = [{"role": "system", "content": BOARD_ASSISTANT_SYSTEM_PROMPT}]
        messages.extend(_serialize_history(conversation_history))
        messages.append(
            {
                "role": "user",
                "content": _build_board_assistant_prompt(board, cleaned_message),
            }
        )

        response_payload = self._create_chat_completion(
            {
                "model": self.settings.model,
                "messages": messages,
                "temperature": 0,
                "provider": {
                    "require_parameters": True,
                },
                "response_format": {
                    "type": "json_schema",
                    "json_schema": {
                        "name": BOARD_ASSISTANT_SCHEMA_NAME,
                        "strict": True,
                        "schema": board_assistant_response_schema(),
                    },
                },
            }
        )

        content = _extract_reply_text(response_payload)
        try:
            parsed = json.loads(content)
        except json.JSONDecodeError as exc:
            raise OpenRouterUpstreamError("OpenRouter returned invalid structured JSON.") from exc

        if not isinstance(parsed, dict):
            raise OpenRouterUpstreamError("OpenRouter structured response was not an object.")

        assistant_message = parsed.get("assistantMessage")
        should_update_board = parsed.get("shouldUpdateBoard")
        updated_board = parsed.get("updatedBoard")

        if not isinstance(assistant_message, str) or not assistant_message.strip():
            raise OpenRouterUpstreamError("OpenRouter structured response was missing assistantMessage.")
        if not isinstance(should_update_board, bool):
            raise OpenRouterUpstreamError("OpenRouter structured response was missing shouldUpdateBoard.")
        if not isinstance(updated_board, dict):
            raise OpenRouterUpstreamError(
                "OpenRouter structured response was missing a valid updatedBoard object."
            )

        return OpenRouterBoardAssistantResult(
            model=self.settings.model,
            assistant_message=assistant_message.strip(),
            should_update_board=should_update_board,
            updated_board=updated_board,
        )

    def _create_chat_completion(self, payload: dict[str, Any]) -> dict[str, Any]:
        if not self.settings.api_key:
            raise OpenRouterConfigError(
                "OpenRouter API key is not configured. Set OPENROUTER_API_KEY in the project root .env or runtime environment."
            )

        headers = {
            "Authorization": f"Bearer {self.settings.api_key}",
            "Content-Type": "application/json",
            "X-Title": self.settings.app_name,
        }
        if self.settings.site_url:
            headers["HTTP-Referer"] = self.settings.site_url

        api_request = request.Request(
            url=f"{self.settings.base_url.rstrip('/')}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST",
        )

        try:
            with self._opener(api_request, timeout=self.settings.timeout_seconds) as response:
                return json.loads(response.read().decode("utf-8"))
        except error.HTTPError as exc:
            detail = _extract_upstream_error(exc)
            raise OpenRouterUpstreamError(detail) from exc
        except error.URLError as exc:
            raise OpenRouterUpstreamError(f"OpenRouter request failed: {exc.reason}") from exc
        except OSError as exc:
            raise OpenRouterUpstreamError(f"OpenRouter request failed: {exc}") from exc
        except json.JSONDecodeError as exc:
            raise OpenRouterUpstreamError("OpenRouter returned invalid JSON.") from exc


def _extract_reply_text(payload: dict[str, Any]) -> str:
    choices = payload.get("choices")
    if not isinstance(choices, list) or not choices:
        raise OpenRouterUpstreamError("OpenRouter response did not include any choices.")

    first_choice = choices[0]
    if not isinstance(first_choice, dict):
        raise OpenRouterUpstreamError("OpenRouter response choice was malformed.")

    message = first_choice.get("message")
    if not isinstance(message, dict):
        raise OpenRouterUpstreamError("OpenRouter response was missing a message payload.")

    content = message.get("content")
    if isinstance(content, str):
        reply = content.strip()
    elif isinstance(content, list):
        text_parts = [
            item["text"]
            for item in content
            if isinstance(item, dict)
            and item.get("type") == "text"
            and isinstance(item.get("text"), str)
        ]
        reply = "".join(text_parts).strip()
    else:
        reply = ""

    if not reply:
        raise OpenRouterUpstreamError("OpenRouter response did not include assistant text.")

    return reply


def board_json_schema() -> dict[str, Any]:
    card_schema = {
        "type": "object",
        "additionalProperties": False,
        "required": ["id", "title", "details"],
        "properties": {
            "id": {"type": "string", "minLength": 1},
            "title": {"type": "string", "minLength": 1},
            "details": {"type": "string"},
        },
    }
    column_schema = {
        "type": "object",
        "additionalProperties": False,
        "required": ["id", "title", "cardIds"],
        "properties": {
            "id": {"type": "string", "minLength": 1},
            "title": {"type": "string", "minLength": 1},
            "cardIds": {
                "type": "array",
                "items": {"type": "string", "minLength": 1},
            },
        },
    }
    return {
        "type": "object",
        "additionalProperties": False,
        "required": ["columns", "cards"],
        "properties": {
            "columns": {
                "type": "array",
                "minItems": 1,
                "items": column_schema,
            },
            "cards": {
                "type": "object",
                "additionalProperties": card_schema,
            },
        },
    }


def board_assistant_response_schema() -> dict[str, Any]:
    return {
        "type": "object",
        "additionalProperties": False,
        "required": ["assistantMessage", "shouldUpdateBoard", "updatedBoard"],
        "properties": {
            "assistantMessage": {
                "type": "string",
                "minLength": 1,
            },
            "shouldUpdateBoard": {
                "type": "boolean",
            },
            "updatedBoard": {
                "description": "Full board document. If shouldUpdateBoard is false, return the current board unchanged.",
                **board_json_schema(),
            },
        },
    }


def _serialize_history(conversation_history: Iterable[ConversationTurn]) -> list[dict[str, str]]:
    serialized_history: list[dict[str, str]] = []
    for turn in conversation_history:
        role = turn.role.strip()
        content = turn.content.strip()
        if role not in {"user", "assistant"} or not content:
            continue
        serialized_history.append({"role": role, "content": content})
    return serialized_history[-MAX_HISTORY_ITEMS:]


def _build_board_assistant_prompt(board: dict[str, Any], user_message: str) -> str:
    board_json = json.dumps(board, ensure_ascii=True, indent=2, sort_keys=True)

    if len(board_json) > _MAX_BOARD_PROMPT_CHARS:
        # Truncate card details to fit within the context budget while keeping
        # all structural information (columns, card IDs, titles) intact.
        trimmed = deepcopy(board)
        for card in trimmed.get("cards", {}).values():
            details = card.get("details", "")
            if len(details) > _CARD_DETAIL_TRUNCATION_LENGTH:
                card["details"] = details[:_CARD_DETAIL_TRUNCATION_LENGTH] + "…"
        board_json = json.dumps(trimmed, ensure_ascii=True, indent=2, sort_keys=True)

    return "\n\n".join(
        [
            "Current board JSON:",
            board_json,
            "Latest user request:",
            user_message,
        ]
    )


def _extract_upstream_error(exc: error.HTTPError) -> str:
    fallback = f"OpenRouter request failed with status {exc.code}."
    try:
        payload = json.loads(exc.read().decode("utf-8"))
    except (OSError, json.JSONDecodeError):
        return fallback

    if isinstance(payload, dict):
        nested_error = payload.get("error")
        if isinstance(nested_error, dict):
            message = nested_error.get("message")
            if isinstance(message, str) and message.strip():
                return message.strip()

        detail = payload.get("detail")
        if isinstance(detail, str) and detail.strip():
            return detail.strip()

    return fallback
