"""Relay runtime entrypoint and automatic client response flow."""

from __future__ import annotations

from dataclasses import dataclass
import logging
from typing import Any

from caspian_sdk import CommClient

from . import store
from .commands import handle_owner_command
from .config import Settings, get_settings
from .llm import RelayLLM

logger = logging.getLogger(__name__)

CLAIM_SUCCESS = (
    "Ownership claimed successfully.\n\n"
    "Relay is ready.\n\n"
    "Before handling clients you can customize your profile.\n\n"
    "Type:\n\nprofile\n\nto view your profile\n\nor\n\nhelp\n\nto see all commands."
)
GENERATION_FAILURE_REPLY = "I'm sorry, I'm unable to respond right now. I'll get back to you soon."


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
        name = str(sender.get("name") or address or "unknown")
        conversation_id = str(getattr(message, "conversation_id", ""))

        if not store.is_owner_claimed(self.settings.db_path):
            self._handle_pre_claim(message, text, channel, address, conversation_id)
            return

        owner = store.get_owner(self.settings.db_path)
        if owner is None:
            logger.error("Owner claim exists but owner record could not be read")
            return
        if self._is_owner(owner, channel, address):
            if not store.update_owner_conversation_id(self.settings.db_path, conversation_id):
                logger.error("Failed to update owner conversation_id")
            self._reply(message, handle_owner_command(text, self.comm_client, self.settings.db_path))
            return

        self._handle_client_message(message, channel, address, conversation_id, name, text)

    def _handle_pre_claim(self, message: Any, text: str, channel: str, address: str, conversation_id: str) -> None:
        claim_code = self.settings.owner_claim_code.strip()
        if claim_code and text.splitlines()[0].strip() == claim_code:
            reply = CLAIM_SUCCESS if store.claim_owner(self.settings.db_path, channel, address, conversation_id) else "Owner is already claimed."
            self._reply(message, reply)
            return
        self._reply(message, "Relay is not set up yet. Ask the owner to provide the claim code.")

    @staticmethod
    def _is_owner(owner: dict[str, Any], channel: str, address: str) -> bool:
        return channel == str(owner.get("channel", "")) and address == str(owner.get("address", ""))

    def _handle_client_message(self, message: Any, channel: str, address: str, conversation_id: str, name: str, text: str) -> None:
        logger.info("Received client message channel=%s address=%s", channel, address)
        client, _ = store.get_or_create_client(self.settings.db_path, channel, address, conversation_id, name)
        if client is None:
            logger.error("Could not store client channel=%s address=%s", channel, address)
            return
        client_id = str(client["id"])
        if not store.log_message(self.settings.db_path, client_id, "in", text):
            logger.error("Failed to store incoming message client_id=%s", client_id)
        else:
            logger.info("Conversation stored client_id=%s", client_id)

        profile = store.get_profile(self.settings.db_path)
        result = self.llm.draft_reply(store.get_history(self.settings.db_path, client_id, limit=20), text, profile)
        reply_text = result.draft if not result.error else GENERATION_FAILURE_REPLY
        if result.error:
            logger.error("Gemini draft generation failed client_id=%s error=%s", client_id, result.error)
        else:
            logger.info("Draft generated client_id=%s", client_id)
        if not store.update_client_draft(self.settings.db_path, client_id, reply_text, result.error):
            logger.error("Failed to store draft client_id=%s", client_id)

        if self._reply(message, reply_text):
            if store.log_message(self.settings.db_path, client_id, "out", reply_text):
                logger.info("Reply sent and stored client_id=%s", client_id)
            else:
                logger.error("Reply sent but outgoing message was not stored client_id=%s", client_id)
        else:
            logger.error("Reply failed client_id=%s", client_id)

    @staticmethod
    def _reply(message: Any, text: str) -> bool:
        try:
            message.reply(text=text)
            return True
        except Exception:
            logger.exception("Failed to send reply")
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
