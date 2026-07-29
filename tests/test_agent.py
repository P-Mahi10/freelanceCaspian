from dataclasses import dataclass

from caspian_sdk import Message

from relay.agent import RelayAgent
from relay.config import Settings
from relay.llm import DraftReply
from relay import store


class StubCommClient:
    def __init__(self):
        self.sent: list[dict] = []
        self.replies: list[dict] = []

    def send_message(self, conversation_id, text=None, blocks=None):
        self.sent.append({"conversation_id": conversation_id, "text": text, "blocks": blocks})

    def reply(self, message_id, text=None, html=None, blocks=None, media=None):
        self.replies.append(
            {
                "message_id": message_id,
                "text": text,
                "html": html,
                "blocks": blocks,
                "media": media,
            }
        )
        return {"ok": True}


class StubLLM:
    def draft_reply(self, client_history, new_message):
        return DraftReply(draft="Proposed reply", confidence=0.77, reason="Reasonable tone")


def _message(
    *,
    msg_id: str,
    channel: str,
    sender: dict,
    text: str,
    conversation_id: str,
    comm: StubCommClient,
) -> Message:
    return Message(
        id=msg_id,
        conversation_id=conversation_id,
        connection_id="conn-1",
        customer_id="cust-1",
        agent_id="agent-1",
        channel=channel,
        sender=sender,
        subject=None,
        text=text,
        html=None,
        _client=comm,
    )


def _build_settings(db_path: str) -> Settings:
    return Settings(
        gemini_api_key="",
        llm_model="gemini-2.5-flash",
        email_username="relay",
        telegram_bot_token="",
        owner_claim_code="CLAIM-123",
        db_path=db_path,
    )


def test_owner_claim_flow(tmp_path):
    db_path = str(tmp_path / "relay.db")
    store.init_db(db_path)

    comm = StubCommClient()
    agent = RelayAgent(comm_client=comm, llm=StubLLM(), settings=_build_settings(db_path))

    before = _message(
        msg_id="m1",
        channel="email",
        sender={"address": "owner@example.com", "name": "Owner"},
        text="hello",
        conversation_id="owner-conv",
        comm=comm,
    )
    agent.handle_message(before)
    assert "not set up yet" in comm.replies[-1]["text"].lower()

    claim = _message(
        msg_id="m2",
        channel="email",
        sender={"address": "owner@example.com", "name": "Owner"},
        text="CLAIM-123",
        conversation_id="owner-conv",
        comm=comm,
    )
    agent.handle_message(claim)
    assert "claimed" in comm.replies[-1]["text"].lower()
    owner = store.get_owner(db_path)
    assert owner is not None
    assert owner["address"] == "owner@example.com"


def test_client_relay_flow(tmp_path):
    db_path = str(tmp_path / "relay.db")
    store.init_db(db_path)
    store.claim_owner(db_path, "email", "owner@example.com", "owner-conv")

    comm = StubCommClient()
    agent = RelayAgent(comm_client=comm, llm=StubLLM(), settings=_build_settings(db_path))

    client_msg = _message(
        msg_id="m3",
        channel="telegram",
        sender={"address": "client1", "name": "Client One"},
        text="Can you share pricing?",
        conversation_id="client-conv",
        comm=comm,
    )
    agent.handle_message(client_msg)

    assert "get back to you shortly" in comm.replies[-1]["text"].lower()
    assert len(comm.sent) == 1
    assert comm.sent[0]["conversation_id"] == "owner-conv"
    assert "send 1" in comm.sent[0]["text"]


def test_owner_command_dispatch_flow(tmp_path):
    db_path = str(tmp_path / "relay.db")
    store.init_db(db_path)
    store.claim_owner(db_path, "email", "owner@example.com", "owner-conv")

    client, _ = store.get_or_create_client(
        db_path,
        channel="telegram",
        address="client2",
        conversation_id="client-conv-2",
        display_name="Client Two",
    )
    store.update_client_draft(db_path, client["id"], "Stored draft", 0.9, "good")

    comm = StubCommClient()
    agent = RelayAgent(comm_client=comm, llm=StubLLM(), settings=_build_settings(db_path))

    owner_msg = _message(
        msg_id="m4",
        channel="email",
        sender={"address": "owner@example.com", "name": "Owner"},
        text="send 1",
        conversation_id="owner-conv",
        comm=comm,
    )
    agent.handle_message(owner_msg)

    assert "sent draft" in comm.replies[-1]["text"].lower()
    assert len(comm.sent) == 1
    assert comm.sent[0]["conversation_id"] == "client-conv-2"
    assert comm.sent[0]["text"] == "Stored draft"
