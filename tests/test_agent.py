from caspian_sdk import Message

from relay import store
from relay.agent import CLAIM_SUCCESS, CLIENT_ACKNOWLEDGEMENT, RelayAgent
from relay.config import Settings
from relay.llm import DraftReply


class StubCommClient:
    def __init__(self): self.sent, self.replies = [], []
    def send_message(self, conversation_id, text=None, blocks=None): self.sent.append({"conversation_id": conversation_id, "text": text, "blocks": blocks})
    def reply(self, message_id, text=None, **kwargs): self.replies.append({"message_id": message_id, "text": text})


class StubLLM:
    def __init__(self, result): self.result = result
    def draft_reply(self, history, message): return self.result


def _settings(db_path): return Settings("", "gemini-2.5-flash", "relay", "", "CLAIM-123", db_path)
def _message(msg_id, channel, address, name, text, conversation_id, comm):
    return Message(id=msg_id, conversation_id=conversation_id, connection_id="c", customer_id="c", agent_id="a", channel=channel, sender={"address": address, "name": name}, subject=None, text=text, html=None, _client=comm)


def test_claim_then_mandatory_review_flow(tmp_path):
    db_path, comm = str(tmp_path / "relay.db"), StubCommClient()
    store.init_db(db_path)
    agent = RelayAgent(comm, StubLLM(DraftReply("Hi! Thanks for reaching out.")), _settings(db_path))
    agent.handle_message(_message("1", "email", "owner@example.com", "Owner", "CLAIM-123", "owner-conv", comm))
    assert comm.replies[-1]["text"] == CLAIM_SUCCESS

    agent.handle_message(_message("2", "telegram", "client", "Client", "Hi", "client-conv", comm))
    assert comm.replies[-1]["text"] == CLIENT_ACKNOWLEDGEMENT
    assert comm.sent[0]["conversation_id"] == "owner-conv"
    assert "Client: Client" in comm.sent[0]["text"]
    assert "Channel: telegram" in comm.sent[0]["text"]
    assert "Original message:\nHi" in comm.sent[0]["text"]
    assert "AI draft:\nHi! Thanks for reaching out." in comm.sent[0]["text"]
    assert "send 1" in comm.sent[0]["text"]
    assert "reply 1 <text>" in comm.sent[0]["text"]

    agent.handle_message(_message("3", "email", "owner@example.com", "Owner", "send 1", "owner-conv", comm))
    assert comm.sent[-1]["conversation_id"] == "client-conv"
    assert comm.sent[-1]["text"] == "Hi! Thanks for reaching out."


def test_llm_failure_still_acknowledges_and_notifies_owner(tmp_path):
    db_path, comm = str(tmp_path / "relay.db"), StubCommClient()
    store.init_db(db_path); store.claim_owner(db_path, "email", "owner@example.com", "owner-conv")
    agent = RelayAgent(comm, StubLLM(DraftReply("Draft unavailable: Gemini failed (timeout).", "timeout")), _settings(db_path))
    agent.handle_message(_message("1", "email", "client@example.com", "Client", "Hi", "client-conv", comm))
    assert comm.replies[-1]["text"] == CLIENT_ACKNOWLEDGEMENT
    assert "Draft unavailable" in comm.sent[0]["text"]
