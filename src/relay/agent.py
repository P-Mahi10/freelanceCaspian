"""Relay runtime entrypoint and mandatory owner-review message flow."""

from __future__ import annotations

from dataclasses import dataclass
import logging
from typing import Any

from caspian_sdk import CommClient, CommError
from caspian_sdk import blocks as b

from . import store
from .commands import handle_owner_command
from .config import Settings, get_settings
from .llm import RelayLLM

logger = logging.getLogger(__name__)

CLIENT_ACKNOWLEDGEMENT = "Thanks! I'll get back to you shortly."
CLAIM_SUCCESS = "Ownership claimed successfully.\nRelay is ready.\nType 'help' to see available commands."


@dataclass
class RelayAgent:
    comm_client: Any
    llm: RelayLLM
    settings: Settings

    def handle_message(self, message: Any) -> None:
        text = (getattr(message, "text", "") or "").strip()
        channel = str(getattr(message, "channel", ""))
        sender = getattr(message, "sender", {}) or {}
        address = str(sender.get("address") or "")
        display_name = str(sender.get("name") or address or "unknown")
        conversation_id = str(getattr(message, "conversation_id", ""))

        if not store.is_owner_claimed(self.settings.db_path):
            self._handle_pre_claim(message, text, channel, address, conversation_id)
            return

        owner = store.get_owner(self.settings.db_path)
        if owner is None:
            logger.error("Owner claim exists but owner record could not be read")
            self._safe_reply(message, "Relay setup is temporarily unavailable. Please try again.")
            return

        if self._is_owner(owner, channel, address):
            if not store.update_owner_conversation_id(self.settings.db_path, conversation_id):
                logger.error("Failed to update owner conversation_id")
            self._safe_reply(message, handle_owner_command(text, self.comm_client, self.settings.db_path))
            return

        self._handle_client_message(message, channel, address, conversation_id, display_name, text, owner)

    def _handle_pre_claim(self, message: Any, text: str, channel: str, address: str, conversation_id: str) -> None:
        if self.settings.owner_claim_code.strip() and text.splitlines()[0].strip() == self.settings.owner_claim_code.strip():
            if store.claim_owner(self.settings.db_path, channel, address, conversation_id):
                self._safe_reply(message, CLAIM_SUCCESS)
            else:
                self._safe_reply(message, "Owner is already claimed.")
            return
        self._safe_reply(message, "Relay is not set up yet. Ask the owner to provide the claim code.")

    @staticmethod
    def _is_owner(owner: dict[str, Any], channel: str, address: str) -> bool:
        return channel == str(owner.get("channel", "")) and address == str(owner.get("address", ""))

    def _handle_client_message(self, message: Any, channel: str, address: str, conversation_id: str, display_name: str, text: str, owner: dict[str, Any]) -> None:
        client, _ = store.get_or_create_client(self.settings.db_path, channel, address, conversation_id, display_name)
        if client is None:
            logger.error("Could not store client channel=%s address=%s", channel, address)
            self._safe_reply(message, CLIENT_ACKNOWLEDGEMENT)
            return

        client_id = str(client["id"])
        if not store.log_message(self.settings.db_path, client_id, "in", text):
            logger.error("Could not log inbound message for client_id=%s", client_id)
        draft = self.llm.draft_reply(store.get_history(self.settings.db_path, client_id, limit=20), text)
        if not store.update_client_draft(self.settings.db_path, client_id, draft.draft):
            logger.error("Could not store draft for client_id=%s", client_id)

        client_index = store.get_client_index(self.settings.db_path, client_id)
        if client_index is None:
            logger.error("Unable to resolve client index for client_id=%s", client_id)
            self._safe_reply(message, CLIENT_ACKNOWLEDGEMENT)
            return

        self._safe_reply(message, CLIENT_ACKNOWLEDGEMENT)
        self._notify_owner_review(owner, client_index, display_name, channel, address, text, draft.draft)

    def _notify_owner_review(self, owner: dict[str, Any], client_index: int, name: str, channel: str, address: str, incoming: str, draft: str) -> None:
        owner_conversation_id = str(owner.get("conversation_id") or "")
        if not owner_conversation_id:
            logger.error("Cannot send owner notification: owner conversation_id is empty")
            return
        owner_text = (
            f"Relay review required — Client {client_index}: {name}\n"
            f"Channel: {channel}\nAddress: {address}\n\n"
            f"Original message:\n{incoming}\n\nAI draft:\n{draft}\n\n"
            f"Commands:\nsend {client_index}\nreply {client_index} <text>"
        )
        logger.info("Sending owner notification...")
        logger.info("Owner conversation_id=%s", owner_conversation_id)
        try:
            self.comm_client.send_message(
                owner_conversation_id,
                text=owner_text,
                blocks=[b.heading("Relay review required"), b.card(title=f"Client {client_index}: {name}", subtitle=f"{channel} - {address}", text=owner_text, buttons=[])],
            )
        except Exception:
            logger.exception("Failed to send owner review notification")

    def _safe_reply(self, message: Any, text: str) -> bool:
        try:
            message.reply(text=text)
            return True
        except CommError as exc:
            logger.exception("Failed to send in-thread reply: %s", exc)
        except Exception:
            logger.exception("Failed to send in-thread reply")
        return False


def build_agent(settings: Settings, comm_client: Any | None = None, llm: RelayLLM | None = None) -> RelayAgent:
    return RelayAgent(comm_client=comm_client or CommClient(), llm=llm or RelayLLM(model=settings.llm_model), settings=settings)


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    settings = get_settings()
    store.init_db(settings.db_path)
    agent = build_agent(settings)
    try:
        agent.comm_client.connect_email(username=settings.email_username)
    except Exception:
        logger.exception("Email connection failed")
    if settings.telegram_bot_token:
        try:
            agent.comm_client.connect_telegram(bot_token=settings.telegram_bot_token)
        except Exception:
            logger.exception("Telegram connection failed")
    @agent.comm_client.on_message
    def _handle(message: Any) -> None:
        agent.handle_message(message)
    try:
        agent.comm_client.listen()
    except Exception:
        logger.exception("Relay listener stopped unexpectedly")


if __name__ == "__main__":
    main()
