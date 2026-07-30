"""Owner inspection and manual follow-up commands."""

from __future__ import annotations

import logging
from typing import Any

from . import store

logger = logging.getLogger(__name__)


def handle_owner_command(command_text: str, comm_client: Any, db_path: str) -> str:
    text = command_text.strip()
    if not text:
        return _help_text()
    parts = text.split()
    verb = parts[0].lower()
    if verb == "help": return _help_text()
    if verb == "list": return _list_clients_text(db_path)
    if verb == "view": return _view_client_text(parts, db_path)
    if verb == "history": return _history_text(parts, db_path)
    if verb == "reply": return _reply_custom(text, parts, comm_client, db_path)
    if verb == "profile": return _profile_text(db_path)
    if verb == "set": return _set_profile(parts, db_path)
    return "Unknown command. Type 'help' to see available commands."


def _help_text() -> str:
    return (
        "Owner commands:\nhelp\nlist\nview <n>\nhistory <n>\nreply <n> <text>\n"
        "profile\nset business <text>\nset services <text>\nset tone <text>\nset portfolio <text>"
    )


def _profile_text(db_path: str) -> str:
    profile = store.get_profile(db_path)
    return (
        f"Business:\n{profile.business}\n\n"
        f"Services:\n{profile.services}\n\n"
        f"Tone:\n{profile.tone}\n\n"
        f"Portfolio:\n{profile.portfolio}"
    )


def _set_profile(parts: list[str], db_path: str) -> str:
    if len(parts) < 3 or parts[1].lower() not in {"business", "services", "tone", "portfolio"}:
        return "Usage: set <business|services|tone|portfolio> <text>"
    field = parts[1].lower()
    value = " ".join(parts[2:]).strip()
    if not value:
        return "Profile value cannot be empty."
    if not store.update_profile(db_path, field, value):
        return "Failed to update profile. Please try again."
    return f"{field.capitalize()} updated successfully."


def _list_clients_text(db_path: str) -> str:
    clients = store.list_clients(db_path)
    if not clients: return "No clients yet."
    items = []
    for index, client in enumerate(clients, start=1):
        name = client.get("display_name") or client.get("address") or "unknown"
        last = _one_line(client.get("last_message_text") or "-")
        items.append(f'{index}. {name}\n   {client.get("channel") or "unknown"}\n   Last: "{last}"')
    return "\n\n".join(items)


def _view_client_text(parts: list[str], db_path: str) -> str:
    index, client = _client_from_parts(parts, db_path, "view")
    if client is None: return index
    history = store.get_history(db_path, str(client["id"]), limit=10)
    name = client.get("display_name") or client.get("address") or "unknown"
    lines = [
        f"Client {index}: {name}",
        f"Channel: {client.get('channel') or 'unknown'}",
        f"Address: {client.get('address') or 'unknown'}",
        f"Last incoming: {_one_line(client.get('last_message_text') or '-')}",
        f"Last AI reply: {_one_line(client.get('last_draft_text') or '-')}",
        "History:",
    ]
    lines.extend(f"- {item['direction']}: {_one_line(item['text'])}" for item in history)
    return "\n".join(lines)


def _history_text(parts: list[str], db_path: str) -> str:
    index, client = _client_from_parts(parts, db_path, "history")
    if client is None: return index
    history = store.get_history(db_path, str(client["id"]), limit=10)
    if not history: return f"No history for client {index}."
    return "\n".join([f"History for client {index}:", *(f"- {item['direction']}: {_one_line(item['text'])}" for item in history)])


def _reply_custom(command_text: str, parts: list[str], comm_client: Any, db_path: str) -> str:
    index, client = _client_from_parts(parts, db_path, "reply")
    if client is None: return index
    if len(parts) < 3: return "Usage: reply <n> <text>"
    body = command_text.split(None, 2)[2].strip()
    if not body: return "Reply text cannot be empty."
    try:
        comm_client.send_message(str(client["conversation_id"]), text=body)
    except Exception:
        logger.exception("Failed sending custom reply to client index=%s", index)
        return "Failed to send message right now. Please try again."
    if not store.log_message(db_path, str(client["id"]), "out", body):
        logger.error("Custom reply sent but was not stored client_index=%s", index)
    return f"Sent custom reply to client {index}."


def _client_from_parts(parts: list[str], db_path: str, command: str) -> tuple[int | str, dict[str, Any] | None]:
    if len(parts) < 2:
        return f"Usage: {command} <n>", None
    try: index = int(parts[1])
    except ValueError: return f"Usage: {command} <n>", None
    client = store.get_client_by_index(db_path, index)
    if index < 1 or client is None: return "Client index out of range. Use 'list' to see valid numbers.", None
    return index, client


def _one_line(value: str) -> str:
    value = str(value).replace("\n", " ").strip()
    return f"{value[:87]}..." if len(value) > 90 else value
