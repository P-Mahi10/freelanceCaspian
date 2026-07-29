"""Deterministic owner command handling.

This module intentionally avoids any LLM usage to keep owner actions predictable
and auditable.
"""

from __future__ import annotations

import logging
from typing import Any

from . import store

logger = logging.getLogger(__name__)


def handle_owner_command(command_text: str, comm_client: Any, db_path: str) -> str:
    """Parse and execute owner-only commands."""
    text = command_text.strip()
    if not text:
        return _help_text()

    parts = text.split()
    verb = parts[0].lower()

    if verb == "help":
        return _help_text()
    if verb == "list":
        return _list_clients_text(db_path)
    if verb == "send":
        return _send_draft(parts, comm_client, db_path)
    if verb == "reply":
        return _reply_custom(text, parts, comm_client, db_path)
    if verb == "history":
        return _history_text(parts, db_path)

    return "Unknown command. Type 'help' to see available commands."


def _help_text() -> str:
    return (
        "Owner commands:\n"
        "help\n"
        "list\n"
        "send <n>\n"
        "reply <n> <text>\n"
        "history <n>"
    )


def _list_clients_text(db_path: str) -> str:
    clients = store.list_clients(db_path)
    if not clients:
        return "No clients yet."

    lines: list[str] = []
    for idx, client in enumerate(clients, start=1):
        name = client.get("display_name") or client.get("address") or "unknown"
        channel = client.get("channel") or "unknown"
        last_msg = (client.get("last_message_text") or "").replace("\n", " ").strip()
        if len(last_msg) > 90:
            last_msg = f"{last_msg[:87]}..."
        confidence = client.get("last_confidence")
        conf_text = f"{float(confidence):.2f}" if confidence is not None else "n/a"
        lines.append(f"{idx}. {name} [{channel}] last='{last_msg or '-'}' conf={conf_text}")
    return "\n".join(lines)


def _parse_index(parts: list[str]) -> int | None:
    if len(parts) < 2:
        return None
    try:
        value = int(parts[1])
    except ValueError:
        return None
    if value < 1:
        return None
    return value


def _send_draft(parts: list[str], comm_client: Any, db_path: str) -> str:
    index = _parse_index(parts)
    if index is None:
        return "Usage: send <n>"

    # Validate index bounds before touching any conversation id.
    client = store.get_client_by_index(db_path, index)
    if client is None:
        return "Client index out of range. Use 'list' to see valid numbers."

    draft = (client.get("last_draft_text") or "").strip()
    if not draft:
        return "No stored draft for that client yet."

    conversation_id = str(client["conversation_id"])
    try:
        comm_client.send_message(conversation_id, text=draft)
    except Exception:
        logger.exception("Failed sending draft to client index=%s", index)
        return "Failed to send message right now. Please try again."

    store.log_message(db_path, str(client["id"]), "out", draft)
    return f"Sent draft to client {index}."


def _reply_custom(command_text: str, parts: list[str], comm_client: Any, db_path: str) -> str:
    index = _parse_index(parts)
    if index is None:
        return "Usage: reply <n> <text>"

    if len(parts) < 3:
        return "Usage: reply <n> <text>"

    prefix = f"{parts[0]} {parts[1]} "
    body = command_text[len(prefix) :].strip() if command_text.startswith(prefix) else " ".join(parts[2:]).strip()
    if not body:
        return "Reply text cannot be empty."

    # Validate index bounds before touching any conversation id.
    client = store.get_client_by_index(db_path, index)
    if client is None:
        return "Client index out of range. Use 'list' to see valid numbers."

    conversation_id = str(client["conversation_id"])
    try:
        comm_client.send_message(conversation_id, text=body)
    except Exception:
        logger.exception("Failed sending custom reply to client index=%s", index)
        return "Failed to send message right now. Please try again."

    store.log_message(db_path, str(client["id"]), "out", body)
    return f"Sent custom reply to client {index}."


def _history_text(parts: list[str], db_path: str) -> str:
    index = _parse_index(parts)
    if index is None:
        return "Usage: history <n>"

    client = store.get_client_by_index(db_path, index)
    if client is None:
        return "Client index out of range. Use 'list' to see valid numbers."

    history = store.get_history(db_path, str(client["id"]), limit=10)
    if not history:
        return f"No history for client {index}."

    lines = [f"History for client {index}:"]
    for item in history:
        direction = str(item.get("direction", "?"))
        text = str(item.get("text", "")).replace("\n", " ").strip()
        lines.append(f"- {direction}: {text}")
    return "\n".join(lines)
