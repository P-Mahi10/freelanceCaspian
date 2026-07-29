"""Relay runtime entrypoint and message handler wiring."""

from __future__ import annotations

from dataclasses import dataclass
import logging
from typing import Any

from caspian_sdk import CommClient
from caspian_sdk import blocks as b

from .commands import handle_owner_command
from .config import Settings, get_settings
from .llm import RelayLLM
from . import store

logger = logging.getLogger(__name__)


@dataclass
class RelayAgent:
    """Application service coordinating owner commands and client relay flow.

    Owner claiming is gated by an explicit shared secret (OWNER_CLAIM_CODE)
    because auto-claiming the first sender is unsafe in public channels.
    """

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
            self._safe_reply(message, "Relay setup is temporarily unavailable. Please try again.")
            return

        if self._is_owner_message(owner, channel, address, conversation_id):
            self._handle_owner_message(message, text)
            return

        self._handle_client_message(
            message=message,
            channel=channel,
            address=address,
            conversation_id=conversation_id,
            display_name=display_name,
            text=text,
            owner=owner,
        )

    def _handle_pre_claim(
        self,
        message: Any,
        text: str,
        channel: str,
        address: str,
        conversation_id: str,
    ) -> None:
        claim_code = self.settings.owner_claim_code.strip()
        if claim_code and text == claim_code:
            claimed = store.claim_owner(self.settings.db_path, channel, address, conversation_id)
            if claimed:
                self._safe_reply(message, "Ownership claimed. Relay is ready.")
            else:
                self._safe_reply(message, "Owner is already claimed.")
            return

        self._safe_reply(message, "Relay is not set up yet. Ask the owner to provide the claim code.")

    def _is_owner_message(
        self,
        owner: dict[str, Any],
        channel: str,
        address: str,
        conversation_id: str,
    ) -> bool:
        return (
            channel == str(owner.get("channel", ""))
            and address == str(owner.get("address", ""))
            and conversation_id == str(owner.get("conversation_id", ""))
        )

    def _handle_owner_message(self, message: Any, text: str) -> None:
        reply_text = handle_owner_command(text, self.comm_client, self.settings.db_path)
        self._safe_reply(message, reply_text)

    def _handle_client_message(
        self,
        message: Any,
        channel: str,
        address: str,
        conversation_id: str,
        display_name: str,
        text: str,
        owner: dict[str, Any],
    ) -> None:
        client_record, _is_new = store.get_or_create_client(
            db_path=self.settings.db_path,
            channel=channel,
            address=address,
            conversation_id=conversation_id,
            display_name=display_name,
        )

        if client_record is None:
            self._safe_reply(message, "Thanks for your message. Please try again shortly.")
            return

        client_id = str(client_record["id"])
        store.log_message(self.settings.db_path, client_id, "in", text)
        history = store.get_history(self.settings.db_path, client_id, limit=20)
        draft = self.llm.draft_reply(history, text)
        store.update_client_draft(
            self.settings.db_path,
            client_id,
            draft=draft.draft,
            confidence=draft.confidence,
            reason=draft.reason,
        )

        self._safe_reply(message, "Thanks - I'll get back to you shortly.")

        clients = store.list_clients(self.settings.db_path)
        client_index = next((idx for idx, c in enumerate(clients, start=1) if c["id"] == client_id), None)
        if client_index is None:
            logger.error("Unable to resolve client index for id=%s", client_id)
            return

        owner_conversation_id = str(owner["conversation_id"])
        owner_text = (
            f"Client {client_index} ({display_name}) wrote:\n{text}\n\n"
            f"Draft:\n{draft.draft}\n\n"
            f"Confidence: {draft.confidence:.2f}\n"
            f"Reason: {draft.reason}\n\n"
            f"Commands: send {client_index} | reply {client_index} <text>"
        )

        try:
            self.comm_client.send_message(
                owner_conversation_id,
                text=owner_text,
                blocks=[
                    b.heading("Relay review required"),
                    b.card(
                        title=f"Client {client_index}: {display_name}",
                        subtitle=f"{channel} - {address}",
                        text=(
                            f"Incoming: {text}\n\n"
                            f"Draft: {draft.draft}\n\n"
                            f"Confidence: {draft.confidence:.2f}\n"
                            f"Reason: {draft.reason}\n\n"
                            f"Use: send {client_index} or reply {client_index} <text>"
                        ),
                        buttons=[],
                    ),
                ],
            )
        except Exception:
            logger.exception("Failed to send owner review card")

        # Deliberate human-in-the-loop choice: drafts are never auto-sent to clients.

    def _safe_reply(self, message: Any, text: str) -> None:
        try:
            message.reply(text=text)
        except Exception:
            logger.exception("Failed to send in-thread reply")


def build_agent(
    settings: Settings,
    comm_client: Any | None = None,
    llm: RelayLLM | None = None,
) -> RelayAgent:
    """Construct a RelayAgent with injectable dependencies for tests."""
    return RelayAgent(
        comm_client=comm_client or CommClient(),
        llm=llm or RelayLLM(model=settings.llm_model),
        settings=settings,
    )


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
        agent.comm_client.listen(ack="One moment...")
    except Exception:
        logger.exception("Relay listener stopped unexpectedly")


if __name__ == "__main__":
    main()
