from __future__ import annotations

import hashlib
import json
import re
import secrets
import sqlite3
from copy import deepcopy
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Callable
from uuid import uuid4

import bcrypt

from app.board_seed import initial_board_data, upgrade_board_data

SCHEMA_VERSION = 2


class StoreError(Exception):
    pass


class ValidationError(StoreError):
    pass


class DuplicateUserError(StoreError):
    pass


class UserNotFoundError(StoreError):
    pass


class ColumnNotFoundError(StoreError):
    pass


class CardNotFoundError(StoreError):
    pass


@dataclass(slots=True)
class DemoCredentials:
    username: str
    password: str


def create_id(prefix: str) -> str:
    return f"{prefix}-{uuid4().hex}"


def utc_now() -> str:
    return datetime.now(UTC).isoformat()


def password_hash(password: str) -> str:
    """Return a bcrypt hash of the given password."""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify password against stored hash.

    Supports both bcrypt hashes (current format) and legacy unsalted SHA-256
    hashes created before the bcrypt migration. On a successful legacy match
    the caller is responsible for upgrading the stored hash.
    """
    # Bcrypt hashes start with $2a$ / $2b$ / $2y$.
    if stored_hash.startswith("$2"):
        try:
            return bcrypt.checkpw(password.encode("utf-8"), stored_hash.encode("utf-8"))
        except Exception:
            return False
    # Legacy SHA-256 fallback for accounts created before the bcrypt upgrade.
    legacy = hashlib.sha256(password.encode("utf-8")).hexdigest()
    return legacy == stored_hash


def normalize_username(username: str) -> str:
    cleaned_username = username.strip()
    if not cleaned_username:
        raise ValidationError("Username is required")
    if not re.fullmatch(r"[A-Za-z0-9_.@-]+", cleaned_username):
        raise ValidationError(
            "Username may contain only letters, numbers, dots, dashes, underscores, and @"
        )
    return cleaned_username


def normalize_password(password: str) -> str:
    cleaned_password = password.strip()
    if not cleaned_password:
        raise ValidationError("Password is required")
    return cleaned_password


class KanbanStore:
    def __init__(self, db_path: Path, demo_credentials: DemoCredentials):
        self.db_path = Path(db_path)
        self.demo_credentials = demo_credentials

    def initialize(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                  id TEXT PRIMARY KEY,
                  username TEXT NOT NULL UNIQUE,
                  password_hash TEXT NOT NULL,
                  created_at TEXT NOT NULL,
                  updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS boards (
                  id TEXT PRIMARY KEY,
                  user_id TEXT NOT NULL UNIQUE,
                  schema_version INTEGER NOT NULL,
                  board_json TEXT NOT NULL CHECK (json_valid(board_json)),
                  created_at TEXT NOT NULL,
                  updated_at TEXT NOT NULL,
                  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS sessions (
                  id TEXT PRIMARY KEY,
                  user_id TEXT NOT NULL,
                  created_at TEXT NOT NULL,
                  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS conversations (
                  id TEXT PRIMARY KEY,
                  user_id TEXT NOT NULL UNIQUE,
                  messages_json TEXT NOT NULL CHECK (json_valid(messages_json)),
                  updated_at TEXT NOT NULL,
                  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                );
                """
            )
            self._seed_demo_user(connection)

    # ------------------------------------------------------------------
    # Auth
    # ------------------------------------------------------------------

    def authenticate_user(self, username: str, password: str) -> bool:
        cleaned_username = username.strip()
        cleaned_password = password.strip()
        if not cleaned_username or not cleaned_password:
            return False

        self.initialize()
        with self._connect() as connection:
            row = connection.execute(
                "SELECT id, password_hash FROM users WHERE username = ?",
                (cleaned_username,),
            ).fetchone()
            if row is None:
                return False

            stored_hash = row["password_hash"]
            if not verify_password(cleaned_password, stored_hash):
                return False

            # Upgrade legacy SHA-256 hashes to bcrypt on first successful login.
            if not stored_hash.startswith("$2"):
                new_hash = password_hash(cleaned_password)
                connection.execute(
                    "UPDATE users SET password_hash = ?, updated_at = ? WHERE id = ?",
                    (new_hash, utc_now(), row["id"]),
                )

            return True

    def create_user(self, username: str, password: str) -> str:
        cleaned_username = normalize_username(username)
        cleaned_password = normalize_password(password)

        self.initialize()
        with self._connect() as connection:
            existing_user = connection.execute(
                "SELECT id FROM users WHERE username = ?",
                (cleaned_username,),
            ).fetchone()
            if existing_user is not None:
                raise DuplicateUserError("Username is already taken")

            now = utc_now()
            user_id = create_id("user")
            connection.execute(
                """
                INSERT INTO users (id, username, password_hash, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    cleaned_username,
                    password_hash(cleaned_password),
                    now,
                    now,
                ),
            )
            self._ensure_board_exists(connection, user_id)
            return cleaned_username

    def user_exists(self, username: str) -> bool:
        cleaned_username = username.strip()
        if not cleaned_username:
            return False

        self.initialize()
        with self._connect() as connection:
            row = connection.execute(
                "SELECT id FROM users WHERE username = ?",
                (cleaned_username,),
            ).fetchone()
            return row is not None

    # ------------------------------------------------------------------
    # Sessions
    # ------------------------------------------------------------------

    def create_session(self, username: str) -> str:
        """Create a new signed session for the given username and return the session ID."""
        self.initialize()
        session_id = secrets.token_hex(32)
        with self._connect() as connection:
            user_id = self._get_user_id(connection, username)
            connection.execute(
                "INSERT INTO sessions (id, user_id, created_at) VALUES (?, ?, ?)",
                (session_id, user_id, utc_now()),
            )
        return session_id

    def get_username_by_session(self, session_id: str) -> str | None:
        """Return the username for a session ID, or None if invalid/expired."""
        if not session_id or not session_id.strip():
            return None

        self.initialize()
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT u.username
                FROM sessions s
                JOIN users u ON u.id = s.user_id
                WHERE s.id = ?
                """,
                (session_id.strip(),),
            ).fetchone()
        return row["username"] if row else None

    def delete_session(self, session_id: str) -> None:
        """Delete a session (logout)."""
        if not session_id or not session_id.strip():
            return

        self.initialize()
        with self._connect() as connection:
            connection.execute(
                "DELETE FROM sessions WHERE id = ?",
                (session_id.strip(),),
            )

    # ------------------------------------------------------------------
    # Board
    # ------------------------------------------------------------------

    def get_board_for_username(self, username: str) -> dict[str, Any]:
        self.initialize()
        with self._connect() as connection:
            user_id = self._get_user_id(connection, username)
            board = self._load_board(connection, user_id)
            return deepcopy(board)

    def rename_column(self, username: str, column_id: str, title: str) -> dict[str, Any]:
        cleaned_title = title.strip()
        if not cleaned_title:
            raise ValidationError("Column title is required")

        def mutate(board: dict[str, Any]) -> dict[str, Any]:
            column = next(
                (item for item in board["columns"] if item["id"] == column_id),
                None,
            )
            if column is None:
                raise ColumnNotFoundError(f"Unknown column: {column_id}")
            column["title"] = cleaned_title
            return board

        return self._mutate_board(username, mutate)

    def create_card(
        self,
        username: str,
        column_id: str,
        title: str,
        details: str,
    ) -> dict[str, Any]:
        cleaned_title = title.strip()
        if not cleaned_title:
            raise ValidationError("Card title is required")

        cleaned_details = details.strip() or "No details yet."

        def mutate(board: dict[str, Any]) -> dict[str, Any]:
            column = next(
                (item for item in board["columns"] if item["id"] == column_id),
                None,
            )
            if column is None:
                raise ColumnNotFoundError(f"Unknown column: {column_id}")

            card_id = create_id("card")
            board["cards"][card_id] = {
                "id": card_id,
                "title": cleaned_title,
                "details": cleaned_details,
            }
            column["cardIds"].append(card_id)
            return board

        return self._mutate_board(username, mutate)

    def update_card(
        self,
        username: str,
        card_id: str,
        title: str,
        details: str,
    ) -> dict[str, Any]:
        cleaned_title = title.strip()
        if not cleaned_title:
            raise ValidationError("Card title is required")

        cleaned_details = details.strip()

        def mutate(board: dict[str, Any]) -> dict[str, Any]:
            card = board["cards"].get(card_id)
            if card is None:
                raise CardNotFoundError(f"Unknown card: {card_id}")
            card["title"] = cleaned_title
            card["details"] = cleaned_details
            return board

        return self._mutate_board(username, mutate)

    def move_card(self, username: str, active_id: str, over_id: str) -> dict[str, Any]:
        def mutate(board: dict[str, Any]) -> dict[str, Any]:
            board["columns"] = move_card_between_columns(
                board["columns"],
                active_id,
                over_id,
            )
            return board

        return self._mutate_board(username, mutate)

    def delete_card(self, username: str, card_id: str) -> dict[str, Any]:
        def mutate(board: dict[str, Any]) -> dict[str, Any]:
            if card_id not in board["cards"]:
                raise CardNotFoundError(f"Unknown card: {card_id}")

            del board["cards"][card_id]
            for column in board["columns"]:
                if card_id in column["cardIds"]:
                    column["cardIds"] = [
                        existing_id
                        for existing_id in column["cardIds"]
                        if existing_id != card_id
                    ]
            return board

        return self._mutate_board(username, mutate)

    def replace_board(self, username: str, board: dict[str, Any]) -> dict[str, Any]:
        validate_board(board)
        self.initialize()
        with self._connect() as connection:
            user_id = self._get_user_id(connection, username)
            next_board = deepcopy(board)
            self._write_board(connection, user_id, next_board)
            return deepcopy(next_board)

    # ------------------------------------------------------------------
    # Conversation
    # ------------------------------------------------------------------

    def get_conversation(self, username: str) -> list[dict[str, Any]]:
        """Return the stored AI conversation messages for a user."""
        self.initialize()
        with self._connect() as connection:
            user_id = self._get_user_id(connection, username)
            row = connection.execute(
                "SELECT messages_json FROM conversations WHERE user_id = ?",
                (user_id,),
            ).fetchone()
        if row is None:
            return []
        return json.loads(row["messages_json"])

    def save_conversation(self, username: str, messages: list[dict[str, Any]]) -> None:
        """Persist the AI conversation messages for a user (upsert)."""
        self.initialize()
        with self._connect() as connection:
            user_id = self._get_user_id(connection, username)
            now = utc_now()
            existing = connection.execute(
                "SELECT id FROM conversations WHERE user_id = ?",
                (user_id,),
            ).fetchone()
            if existing is None:
                connection.execute(
                    """
                    INSERT INTO conversations (id, user_id, messages_json, updated_at)
                    VALUES (?, ?, ?, ?)
                    """,
                    (create_id("conv"), user_id, json.dumps(messages), now),
                )
            else:
                connection.execute(
                    "UPDATE conversations SET messages_json = ?, updated_at = ? WHERE user_id = ?",
                    (json.dumps(messages), now, user_id),
                )

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _mutate_board(
        self,
        username: str,
        mutator: Callable[[dict[str, Any]], dict[str, Any]],
    ) -> dict[str, Any]:
        self.initialize()
        with self._connect() as connection:
            user_id = self._get_user_id(connection, username)
            board = self._load_board(connection, user_id)
            next_board = mutator(deepcopy(board))
            validate_board(next_board)
            self._write_board(connection, user_id, next_board)
            return deepcopy(next_board)

    def _seed_demo_user(self, connection: sqlite3.Connection) -> None:
        existing_user = connection.execute(
            "SELECT id, password_hash FROM users WHERE username = ?",
            (self.demo_credentials.username,),
        ).fetchone()

        if existing_user is None:
            now = utc_now()
            user_id = create_id("user")
            connection.execute(
                """
                INSERT INTO users (id, username, password_hash, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    self.demo_credentials.username,
                    password_hash(self.demo_credentials.password),
                    now,
                    now,
                ),
            )
        else:
            user_id = existing_user["id"]
            # Always keep the demo user's hash current (handles legacy SHA-256 → bcrypt upgrade).
            current_hash = existing_user["password_hash"]
            if not current_hash.startswith("$2"):
                connection.execute(
                    "UPDATE users SET password_hash = ?, updated_at = ? WHERE id = ?",
                    (password_hash(self.demo_credentials.password), utc_now(), user_id),
                )

        self._ensure_board_exists(connection, user_id)

    def _ensure_board_exists(self, connection: sqlite3.Connection, user_id: str) -> None:
        existing_board = connection.execute(
            "SELECT id FROM boards WHERE user_id = ?",
            (user_id,),
        ).fetchone()

        if existing_board is None:
            now = utc_now()
            board = initial_board_data()
            validate_board(board)
            connection.execute(
                """
                INSERT INTO boards (id, user_id, schema_version, board_json, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    create_id("board"),
                    user_id,
                    SCHEMA_VERSION,
                    json.dumps(board),
                    now,
                    now,
                ),
            )

    def _load_board(self, connection: sqlite3.Connection, user_id: str) -> dict[str, Any]:
        row = connection.execute(
            "SELECT board_json, schema_version FROM boards WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        if row is None:
            raise UserNotFoundError("Board not found for user")

        board = json.loads(row["board_json"])
        next_board = upgrade_board_data(board)
        validate_board(next_board)

        if next_board != board or row["schema_version"] != SCHEMA_VERSION:
            self._write_board(connection, user_id, next_board)

        return next_board

    def _write_board(
        self,
        connection: sqlite3.Connection,
        user_id: str,
        board: dict[str, Any],
    ) -> None:
        connection.execute(
            """
            UPDATE boards
            SET board_json = ?, schema_version = ?, updated_at = ?
            WHERE user_id = ?
            """,
            (
                json.dumps(board),
                SCHEMA_VERSION,
                utc_now(),
                user_id,
            ),
        )

    def _get_user_id(self, connection: sqlite3.Connection, username: str) -> str:
        row = connection.execute(
            "SELECT id FROM users WHERE username = ?",
            (username,),
        ).fetchone()
        if row is None:
            raise UserNotFoundError(f"Unknown user: {username}")
        return row["id"]

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection


def validate_board(board: dict[str, Any]) -> None:
    columns = board.get("columns")
    cards = board.get("cards")

    if not isinstance(columns, list) or not columns:
        raise ValidationError("Board must contain at least one column")
    if not isinstance(cards, dict):
        raise ValidationError("Board cards must be an object")

    seen_column_ids: set[str] = set()
    seen_card_references: set[str] = set()

    for column in columns:
        column_id = str(column.get("id", "")).strip()
        title = str(column.get("title", "")).strip()
        card_ids = column.get("cardIds")

        if not column_id:
            raise ValidationError("Column id is required")
        if column_id in seen_column_ids:
            raise ValidationError(f"Duplicate column id: {column_id}")
        if not title:
            raise ValidationError("Column title is required")
        if not isinstance(card_ids, list):
            raise ValidationError("Column cardIds must be an array")

        seen_column_ids.add(column_id)
        for card_id in card_ids:
            if card_id not in cards:
                raise ValidationError(f"Unknown card id in column: {card_id}")
            if card_id in seen_card_references:
                raise ValidationError(f"Card appears in multiple columns: {card_id}")
            seen_card_references.add(card_id)

    for card_id, card in cards.items():
        if str(card.get("id", "")).strip() != card_id:
            raise ValidationError(f"Card key/id mismatch: {card_id}")
        if not str(card.get("title", "")).strip():
            raise ValidationError(f"Card title is required: {card_id}")
        details = card.get("details")
        if not isinstance(details, str):
            raise ValidationError(f"Card details must be a string: {card_id}")


def is_column_id(columns: list[dict[str, Any]], value: str) -> bool:
    return any(column["id"] == value for column in columns)


def find_column_id(columns: list[dict[str, Any]], value: str) -> str | None:
    if is_column_id(columns, value):
        return value

    for column in columns:
        if value in column["cardIds"]:
            return column["id"]

    return None


def move_card_between_columns(
    columns: list[dict[str, Any]],
    active_id: str,
    over_id: str,
) -> list[dict[str, Any]]:
    next_columns = deepcopy(columns)
    active_column_id = find_column_id(next_columns, active_id)
    over_column_id = find_column_id(next_columns, over_id)

    if active_column_id is None or over_column_id is None:
        raise CardNotFoundError("Active or target position could not be resolved")

    active_column = next(
        (column for column in next_columns if column["id"] == active_column_id),
        None,
    )
    over_column = next(
        (column for column in next_columns if column["id"] == over_column_id),
        None,
    )
    if active_column is None or over_column is None:
        raise CardNotFoundError("Active or target column could not be resolved")

    is_over_column = is_column_id(next_columns, over_id)

    if active_column_id == over_column_id:
        if is_over_column:
            next_card_ids = [card_id for card_id in active_column["cardIds"] if card_id != active_id]
            next_card_ids.append(active_id)
            active_column["cardIds"] = next_card_ids
            return next_columns

        old_index = active_column["cardIds"].index(active_id)
        new_index = active_column["cardIds"].index(over_id)
        if old_index == new_index:
            return next_columns

        next_card_ids = list(active_column["cardIds"])
        next_card_ids.pop(old_index)
        next_card_ids.insert(new_index, active_id)
        active_column["cardIds"] = next_card_ids
        return next_columns

    if active_id not in active_column["cardIds"]:
        raise CardNotFoundError(f"Unknown card: {active_id}")

    next_active_card_ids = list(active_column["cardIds"])
    next_active_card_ids.remove(active_id)

    next_over_card_ids = list(over_column["cardIds"])
    if is_over_column:
        next_over_card_ids.append(active_id)
    else:
        if over_id not in over_column["cardIds"]:
            raise CardNotFoundError(f"Unknown target card: {over_id}")
        insert_index = next_over_card_ids.index(over_id)
        next_over_card_ids.insert(insert_index, active_id)

    active_column["cardIds"] = next_active_card_ids
    over_column["cardIds"] = next_over_card_ids
    return next_columns
