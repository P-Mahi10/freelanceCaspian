"""SQLite persistence layer for Relay.

Every function uses a short-lived sqlite connection to avoid shared-connection
coordination and stay thread-safe with minimal complexity.
"""

from __future__ import annotations

from contextlib import closing
from datetime import datetime, timezone
import logging
import sqlite3
from typing import Any
from uuid import uuid4

from .profile import Profile

logger = logging.getLogger(__name__)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _connect(db_path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def _row_to_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    if row is None:
        return None
    return dict(row)


def _client_select_sql() -> str:
    return (
        """
        SELECT id, channel, address, conversation_id, display_name,
               last_message_text, last_draft_text, created_at
        FROM clients
        """
    )


def init_db(db_path: str) -> None:
    """Create required tables if they do not exist."""
    try:
        with closing(_connect(db_path)) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS owner (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    channel TEXT NOT NULL,
                    address TEXT NOT NULL,
                    conversation_id TEXT NOT NULL,
                    claimed_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS clients (
                    id TEXT PRIMARY KEY,
                    channel TEXT NOT NULL,
                    address TEXT NOT NULL,
                    conversation_id TEXT NOT NULL,
                    display_name TEXT,
                    last_message_text TEXT,
                    last_draft_text TEXT,
                    last_error TEXT,
                    created_at TEXT NOT NULL,
                    UNIQUE(channel, address)
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    client_id TEXT NOT NULL,
                    direction TEXT NOT NULL CHECK(direction IN ('in','out')),
                    text TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(client_id) REFERENCES clients(id)
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS profile (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    business TEXT NOT NULL,
                    services TEXT NOT NULL,
                    tone TEXT NOT NULL,
                    portfolio TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                INSERT OR IGNORE INTO profile (id, business, services, tone, portfolio)
                VALUES (1, ?, ?, ?, ?)
                """,
                ("Service Provider", "General freelance services", "Professional", "Not provided"),
            )
            columns = {row["name"] for row in conn.execute("PRAGMA table_info(clients)")}
            if "last_error" not in columns:
                conn.execute("ALTER TABLE clients ADD COLUMN last_error TEXT")
            conn.commit()
    except sqlite3.Error:
        logger.exception("Failed to initialize Relay database")


def is_owner_claimed(db_path: str) -> bool:
    try:
        with closing(_connect(db_path)) as conn:
            row = conn.execute("SELECT 1 FROM owner WHERE id = ?", (1,)).fetchone()
            return row is not None
    except sqlite3.Error:
        logger.exception("Failed to check owner claim state")
        return False


def claim_owner(db_path: str, channel: str, address: str, conversation_id: str) -> bool:
    """Claim the singleton owner record.

    Returns True when the owner was claimed in this call, False when already
    claimed (idempotent behavior) or on database failure.
    """
    try:
        with closing(_connect(db_path)) as conn:
            row = conn.execute("SELECT 1 FROM owner WHERE id = ?", (1,)).fetchone()
            if row is not None:
                return False

            conn.execute(
                """
                INSERT INTO owner (id, channel, address, conversation_id, claimed_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (1, channel, address, conversation_id, _now_iso()),
            )
            conn.commit()
            return True
    except sqlite3.Error:
        logger.exception("Failed to claim owner")
        return False


def get_owner(db_path: str) -> dict[str, Any] | None:
    try:
        with closing(_connect(db_path)) as conn:
            row = conn.execute(
                """
                SELECT id, channel, address, conversation_id, claimed_at
                FROM owner
                WHERE id = ?
                """,
                (1,),
            ).fetchone()
            return _row_to_dict(row)
    except sqlite3.Error:
        logger.exception("Failed to fetch owner")
        return None


def get_profile(db_path: str) -> Profile:
    """Return the saved freelancer profile, or defaults if storage is unavailable."""
    default = Profile()
    try:
        with closing(_connect(db_path)) as conn:
            row = conn.execute("SELECT business, services, tone, portfolio FROM profile WHERE id = 1").fetchone()
            if row is None:
                return default
            return Profile(**dict(row))
    except sqlite3.Error:
        logger.exception("Failed to fetch freelancer profile")
        return default


def update_profile(db_path: str, field: str, value: str) -> bool:
    """Update one validated profile field."""
    if field not in {"business", "services", "tone", "portfolio"}:
        raise ValueError(f"Unknown profile field: {field}")
    try:
        with closing(_connect(db_path)) as conn:
            conn.execute(f"UPDATE profile SET {field} = ? WHERE id = 1", (value,))
            conn.commit()
            return True
    except sqlite3.Error:
        logger.exception("Failed to update freelancer profile field=%s", field)
        return False


def get_or_create_client(
    db_path: str,
    channel: str,
    address: str,
    conversation_id: str,
    display_name: str,
) -> tuple[dict[str, Any] | None, bool]:
    """Get existing client by (channel, address) or create one."""
    try:
        with closing(_connect(db_path)) as conn:
            existing = conn.execute(
                """
                  SELECT id, channel, address, conversation_id, display_name,
                      last_message_text, last_draft_text, created_at
                FROM clients
                WHERE channel = ? AND address = ?
                """,
                (channel, address),
            ).fetchone()

            if existing is not None:
                conn.execute(
                    """
                    UPDATE clients
                    SET conversation_id = ?, display_name = ?
                    WHERE id = ?
                    """,
                    (conversation_id, display_name, existing["id"]),
                )
                conn.commit()
                refreshed = conn.execute(
                    """
                      SELECT id, channel, address, conversation_id, display_name,
                          last_message_text, last_draft_text, created_at
                    FROM clients
                    WHERE id = ?
                    """,
                    (existing["id"],),
                ).fetchone()
                return _row_to_dict(refreshed), False

            client_id = str(uuid4())
            created_at = _now_iso()
            conn.execute(
                """
                INSERT INTO clients (
                    id, channel, address, conversation_id, display_name,
                    last_message_text, last_draft_text, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    client_id,
                    channel,
                    address,
                    conversation_id,
                    display_name,
                    None,
                    None,
                    created_at,
                ),
            )
            conn.commit()

            created = conn.execute(
                """
                  SELECT id, channel, address, conversation_id, display_name,
                      last_message_text, last_draft_text, created_at
                FROM clients
                WHERE id = ?
                """,
                (client_id,),
            ).fetchone()
            return _row_to_dict(created), True
    except sqlite3.Error:
        logger.exception("Failed to get or create client")
        return None, False


def list_clients(db_path: str) -> list[dict[str, Any]]:
    try:
        with closing(_connect(db_path)) as conn:
            rows = conn.execute(
                _client_select_sql() + " ORDER BY created_at ASC, id ASC"
            ).fetchall()
            return [dict(row) for row in rows]
    except sqlite3.Error:
        logger.exception("Failed to list clients")
        return []


def get_client(db_path: str, client_id: str) -> dict[str, Any] | None:
    try:
        with closing(_connect(db_path)) as conn:
            row = conn.execute(
                """
                SELECT id, channel, address, conversation_id, display_name,
                       last_message_text, last_draft_text, last_error, created_at
                FROM clients
                WHERE id = ?
                """,
                (client_id,),
            ).fetchone()
            return _row_to_dict(row)
    except sqlite3.Error:
        logger.exception("Failed to fetch client by id")
        return None


def get_client_by_index(db_path: str, index: int) -> dict[str, Any] | None:
    """Return the 1-based indexed client ordered by created_at, or None."""
    if index < 1:
        return None

    clients = list_clients(db_path)
    zero_based = index - 1
    if zero_based >= len(clients):
        return None
    return clients[zero_based]


def update_owner_conversation_id(db_path: str, conversation_id: str) -> bool:
    """Keep the proactive-notification destination current."""
    try:
        with closing(_connect(db_path)) as conn:
            conn.execute("UPDATE owner SET conversation_id = ?", (conversation_id,))
            conn.commit()
            return True
    except sqlite3.Error:
        logger.exception("Failed to update owner conversation_id")
        return False



def update_client_draft(
    db_path: str,
    client_id: str,
    draft: str,
    error: str | None = None,
) -> bool:
    try:
        with closing(_connect(db_path)) as conn:
            conn.execute(
                """
                UPDATE clients SET last_draft_text = ?, last_error = ?
                WHERE id = ?
                """,
                (draft, error, client_id),
            )
            conn.commit()
            return True
    except sqlite3.Error:
        logger.exception("Failed to update client draft")
        return False


def get_client_index(db_path: str, client_id: str) -> int | None:
    """Return the stable 1-based client number used by owner commands."""
    for index, client in enumerate(list_clients(db_path), start=1):
        if client["id"] == client_id:
            return index
    return None


def log_message(db_path: str, client_id: str, direction: str, text: str) -> bool:
    try:
        with closing(_connect(db_path)) as conn:
            conn.execute(
                """
                INSERT INTO messages (client_id, direction, text, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (client_id, direction, text, _now_iso()),
            )
            if direction == "in":
                conn.execute(
                    """
                    UPDATE clients
                    SET last_message_text = ?
                    WHERE id = ?
                    """,
                    (text, client_id),
                )
            conn.commit()
            return True
    except sqlite3.Error:
        logger.exception("Failed to log message")
        return False


def get_history(db_path: str, client_id: str, limit: int) -> list[dict[str, Any]]:
    try:
        with closing(_connect(db_path)) as conn:
            rows = conn.execute(
                """
                SELECT id, client_id, direction, text, created_at
                FROM messages
                WHERE client_id = ?
                ORDER BY created_at DESC, id DESC
                LIMIT ?
                """,
                (client_id, limit),
            ).fetchall()

            # Reorder oldest->newest for prompt readability.
            return [dict(row) for row in reversed(rows)]
    except sqlite3.Error:
        logger.exception("Failed to fetch client history")
        return []
