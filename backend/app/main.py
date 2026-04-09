import logging
import os
import time
from collections import defaultdict
from pathlib import Path
from typing import Any, Literal

from fastapi import Cookie, FastAPI, HTTPException, Request, Response, status
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from pydantic import Field

from app.ai import (
    DEFAULT_CONNECTIVITY_PROMPT,
    ConversationTurn,
    OpenRouterClient,
    OpenRouterBoardAssistantResult,
    OpenRouterConfigError,
    OpenRouterProbeResult,
    OpenRouterUpstreamError,
)
from app.config import load_openrouter_settings
from app.store import (
    CardNotFoundError,
    ColumnNotFoundError,
    DuplicateUserError,
    DemoCredentials,
    KanbanStore,
    UserNotFoundError,
    ValidationError,
)

APP_DIR = Path(__file__).resolve().parent
FALLBACK_STATIC_DIR = APP_DIR / "static"
REPO_ROOT = APP_DIR.parents[1]
FRONTEND_EXPORT_DIR = REPO_ROOT / "frontend" / "out"
DEFAULT_DB_PATH = REPO_ROOT / "backend" / "data" / "kanban.db"
SESSION_COOKIE_NAME = "kanban_studio_session"
DEMO_USERNAME = "user"
DEMO_PASSWORD = "password"

logger = logging.getLogger("kanban_studio")


# ---------------------------------------------------------------------------
# Pydantic request models
# ---------------------------------------------------------------------------

class LoginRequest(BaseModel):
    username: str
    password: str


class RegisterRequest(BaseModel):
    username: str
    password: str


class RenameColumnRequest(BaseModel):
    title: str


class CreateCardRequest(BaseModel):
    column_id: str
    title: str
    details: str = ""


class UpdateCardRequest(BaseModel):
    title: str
    details: str = ""


class MoveCardRequest(BaseModel):
    over_id: str = Field(alias="overId")


class AIConnectivityRequest(BaseModel):
    prompt: str = DEFAULT_CONNECTIVITY_PROMPT


class ConversationMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1)


class AIBoardAssistantRequest(BaseModel):
    message: str = Field(min_length=1)
    history: list[ConversationMessage] = Field(default_factory=list)


class SaveConversationRequest(BaseModel):
    messages: list[dict[str, Any]]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def session_payload(
    authenticated: bool,
    username: str | None = None,
) -> dict[str, str | bool | None]:
    return {
        "authenticated": authenticated,
        "username": username if authenticated else None,
    }


def resolve_frontend_dir(frontend_dir: Path | None = None) -> Path:
    if frontend_dir is not None:
        return frontend_dir

    if FRONTEND_EXPORT_DIR.exists():
        return FRONTEND_EXPORT_DIR

    return FALLBACK_STATIC_DIR


def resolve_db_path(db_path: Path | None = None) -> Path:
    if db_path is not None:
        return db_path

    configured_path = os.environ.get("KANBAN_DB_PATH") or os.environ.get("DATABASE_PATH")
    if configured_path:
        return Path(configured_path)

    return DEFAULT_DB_PATH


def should_use_secure_cookie(request: Request) -> bool:
    override = os.environ.get("SESSION_COOKIE_SECURE")
    if override is not None:
        return override.strip().lower() in {"1", "true", "yes", "on"}

    forwarded_proto = request.headers.get("x-forwarded-proto", "").split(",")[0].strip()
    if forwarded_proto:
        return forwarded_proto == "https"

    return request.url.scheme == "https"


def resolve_authenticated_username(
    store: KanbanStore,
    session_cookie: str | None,
) -> str | None:
    if session_cookie is None:
        return None
    return store.get_username_by_session(session_cookie)


def require_authenticated_username(
    store: KanbanStore,
    session_cookie: str | None,
) -> str:
    username = resolve_authenticated_username(store, session_cookie)
    if username is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )
    return username


def structured_output_error_detail(error: OpenRouterUpstreamError) -> str:
    if str(error) == "Provider returned error":
        return (
            "Provider returned error. The configured OpenRouter model/provider may not support "
            "structured outputs for response_format json_schema. Set OPENROUTER_MODEL to a model "
            "listed by OpenRouter as supporting structured outputs and try again."
        )
    return str(error)


def get_client_ip(request: Request) -> str:
    forwarded_for = request.headers.get("x-forwarded-for")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


# ---------------------------------------------------------------------------
# App factory
# ---------------------------------------------------------------------------

def _make_rate_limiter(max_calls: int = 5, window_seconds: int = 60):
    """Return a per-app-instance rate-limiter function.

    Keeping the bucket dict inside the closure means each ``create_app()``
    call gets its own independent state — important for tests that call
    ``create_app()`` multiple times in the same process.
    """
    buckets: dict[str, list[float]] = defaultdict(list)

    def is_limited(key: str) -> bool:
        now = time.time()
        buckets[key] = [t for t in buckets[key] if now - t < window_seconds]
        if len(buckets[key]) >= max_calls:
            return True
        buckets[key].append(now)
        return False

    return is_limited


def create_app(
    frontend_dir: Path | None = None,
    db_path: Path | None = None,
    ai_client: Any | None = None,
) -> FastAPI:
    app = FastAPI(title="Kanban Studio API")
    _is_rate_limited = _make_rate_limiter()
    store = KanbanStore(
        db_path=resolve_db_path(db_path),
        demo_credentials=DemoCredentials(
            username=DEMO_USERNAME,
            password=DEMO_PASSWORD,
        ),
    )
    resolved_ai_client = ai_client or OpenRouterClient(load_openrouter_settings())

    # -----------------------------------------------------------------------
    # Logging middleware
    # -----------------------------------------------------------------------

    @app.middleware("http")
    async def log_requests(request: Request, call_next: Any) -> Any:
        start = time.perf_counter()
        response = await call_next(request)
        duration_ms = (time.perf_counter() - start) * 1000
        logger.info(
            "%s %s %d %.0fms",
            request.method,
            request.url.path,
            response.status_code,
            duration_ms,
        )
        return response

    # -----------------------------------------------------------------------
    # Error mapping
    # -----------------------------------------------------------------------

    def handle_store_error(error: Exception) -> None:
        if isinstance(error, ValidationError):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(error),
            ) from error
        if isinstance(error, DuplicateUserError):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=str(error),
            ) from error
        if isinstance(error, (ColumnNotFoundError, CardNotFoundError, UserNotFoundError)):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=str(error),
            ) from error
        raise error

    # -----------------------------------------------------------------------
    # Health + session
    # -----------------------------------------------------------------------

    @app.get("/api/health")
    async def healthcheck() -> dict[str, str]:
        return {
            "status": "ok",
            "service": "kanban-backend",
        }

    @app.get("/api/session")
    async def read_session(
        session_cookie: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    ) -> dict[str, str | bool | None]:
        username = resolve_authenticated_username(store, session_cookie)
        return session_payload(username is not None, username)

    # -----------------------------------------------------------------------
    # Auth
    # -----------------------------------------------------------------------

    @app.post("/api/login")
    async def login(
        request: Request,
        payload: LoginRequest,
        response: Response,
    ) -> dict[str, str | bool]:
        ip = get_client_ip(request)
        if _is_rate_limited(f"login:{ip}"):
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many login attempts. Please wait a minute and try again.",
            )

        if not store.authenticate_user(payload.username, payload.password):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid credentials",
            )
        username = payload.username.strip()
        session_id = store.create_session(username)

        response.set_cookie(
            key=SESSION_COOKIE_NAME,
            value=session_id,
            httponly=True,
            max_age=60 * 60 * 12,
            path="/",
            samesite="lax",
            secure=should_use_secure_cookie(request),
        )
        return {
            "authenticated": True,
            "username": username,
        }

    @app.post("/api/register")
    async def register(
        request: Request,
        payload: RegisterRequest,
        response: Response,
    ) -> dict[str, str | bool]:
        ip = get_client_ip(request)
        if _is_rate_limited(f"register:{ip}"):
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many registration attempts. Please wait a minute and try again.",
            )

        try:
            username = store.create_user(payload.username, payload.password)
        except Exception as error:
            handle_store_error(error)
            raise

        session_id = store.create_session(username)
        response.set_cookie(
            key=SESSION_COOKIE_NAME,
            value=session_id,
            httponly=True,
            max_age=60 * 60 * 12,
            path="/",
            samesite="lax",
            secure=should_use_secure_cookie(request),
        )
        return {
            "authenticated": True,
            "username": username,
        }

    @app.post("/api/logout")
    async def logout(
        response: Response,
        session_cookie: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    ) -> dict[str, str | bool | None]:
        if session_cookie:
            store.delete_session(session_cookie)
        response.delete_cookie(key=SESSION_COOKIE_NAME, path="/", samesite="lax")
        return session_payload(False)

    # -----------------------------------------------------------------------
    # Board
    # -----------------------------------------------------------------------

    @app.get("/api/board")
    async def read_board(
        session_cookie: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    ) -> dict[str, Any]:
        username = require_authenticated_username(store, session_cookie)
        try:
            return store.get_board_for_username(username)
        except Exception as error:
            handle_store_error(error)
            raise

    @app.patch("/api/board/columns/{column_id}")
    async def rename_column(
        column_id: str,
        payload: RenameColumnRequest,
        session_cookie: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    ) -> dict[str, Any]:
        username = require_authenticated_username(store, session_cookie)
        try:
            return store.rename_column(username, column_id, payload.title)
        except Exception as error:
            handle_store_error(error)
            raise

    @app.post("/api/board/cards")
    async def create_card(
        payload: CreateCardRequest,
        session_cookie: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    ) -> dict[str, Any]:
        username = require_authenticated_username(store, session_cookie)
        try:
            return store.create_card(
                username=username,
                column_id=payload.column_id,
                title=payload.title,
                details=payload.details,
            )
        except Exception as error:
            handle_store_error(error)
            raise

    @app.patch("/api/board/cards/{card_id}")
    async def update_card(
        card_id: str,
        payload: UpdateCardRequest,
        session_cookie: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    ) -> dict[str, Any]:
        username = require_authenticated_username(store, session_cookie)
        try:
            return store.update_card(
                username=username,
                card_id=card_id,
                title=payload.title,
                details=payload.details,
            )
        except Exception as error:
            handle_store_error(error)
            raise

    @app.post("/api/board/cards/{card_id}/move")
    async def move_card(
        card_id: str,
        payload: MoveCardRequest,
        session_cookie: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    ) -> dict[str, Any]:
        username = require_authenticated_username(store, session_cookie)
        try:
            return store.move_card(username, card_id, payload.over_id)
        except Exception as error:
            handle_store_error(error)
            raise

    @app.delete("/api/board/cards/{card_id}")
    async def delete_card(
        card_id: str,
        session_cookie: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    ) -> dict[str, Any]:
        username = require_authenticated_username(store, session_cookie)
        try:
            return store.delete_card(username, card_id)
        except Exception as error:
            handle_store_error(error)
            raise

    # -----------------------------------------------------------------------
    # Conversation
    # -----------------------------------------------------------------------

    @app.get("/api/conversation")
    async def get_conversation(
        session_cookie: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    ) -> dict[str, Any]:
        username = require_authenticated_username(store, session_cookie)
        try:
            messages = store.get_conversation(username)
            return {"messages": messages}
        except Exception as error:
            handle_store_error(error)
            raise

    @app.post("/api/conversation")
    async def save_conversation(
        payload: SaveConversationRequest,
        session_cookie: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    ) -> dict[str, bool]:
        username = require_authenticated_username(store, session_cookie)
        try:
            store.save_conversation(username, payload.messages)
            return {"ok": True}
        except Exception as error:
            handle_store_error(error)
            raise

    # -----------------------------------------------------------------------
    # AI
    # -----------------------------------------------------------------------

    @app.post("/api/ai/connectivity")
    async def ai_connectivity(
        payload: AIConnectivityRequest,
        session_cookie: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    ) -> dict[str, Any]:
        require_authenticated_username(store, session_cookie)
        try:
            result: OpenRouterProbeResult = resolved_ai_client.connectivity_probe(payload.prompt)
        except OpenRouterConfigError as error:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=str(error),
            ) from error
        except OpenRouterUpstreamError as error:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=str(error),
            ) from error

        return {
            "ok": True,
            "model": result.model,
            "prompt": result.prompt,
            "reply": result.reply,
        }

    @app.post("/api/ai/board-assistant")
    async def ai_board_assistant(
        payload: AIBoardAssistantRequest,
        session_cookie: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    ) -> dict[str, Any]:
        username = require_authenticated_username(store, session_cookie)
        current_board = store.get_board_for_username(username)
        history = [
            ConversationTurn(role=message.role, content=message.content)
            for message in payload.history
        ]

        try:
            result: OpenRouterBoardAssistantResult = resolved_ai_client.board_assistant(
                board=current_board,
                user_message=payload.message,
                conversation_history=history,
            )
        except OpenRouterConfigError as error:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=str(error),
            ) from error
        except OpenRouterUpstreamError as error:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=structured_output_error_detail(error),
            ) from error

        next_board = current_board
        board_updated = False

        if result.should_update_board:
            if result.updated_board is None:
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="Model requested a board update without returning board data.",
                )
            try:
                next_board = store.replace_board(username, result.updated_board)
            except ValidationError as error:
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail=f"Model returned invalid board update: {error}",
                ) from error
            board_updated = next_board != current_board

        return {
            "assistantMessage": result.assistant_message,
            "board": next_board,
            "boardUpdated": board_updated,
            "model": result.model,
        }

    app.mount(
        "/",
        StaticFiles(directory=resolve_frontend_dir(frontend_dir), html=True),
        name="frontend",
    )

    return app


app = create_app()
