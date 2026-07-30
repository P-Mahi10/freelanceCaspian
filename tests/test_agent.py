from caspian_sdk import Message

from relay import store
from relay.agent import CLAIM_SUCCESS, GENERATION_FAILURE_REPLY, RelayAgent
from relay.config import Settings
from relay.llm import DraftReply


class StubCommClient:
    def __init__(self): self.sent, self.replies = [], []
    def send_message(self, conversation_id, text=None, blocks=None): self.sent.append({"conversation_id": conversation_id, "text": text})
    def reply(self, message_id, text=None, **kwargs): self.replies.append({"message_id": message_id, "text": text})


class StubLLM:
    def __init__(self, result): self.result = result
    def draft_reply(self, history, message, profile): return self.result


def _settings(path): return Settings("", "gemini-2.5-flash", "relay", "", "CLAIM-123", path)
def _message(msg_id, channel, address, name, text, conversation_id, comm):
    return Message(id=msg_id, conversation_id=conversation_id, connection_id="c", customer_id="c", agent_id="a", channel=channel, sender={"address": address, "name": name}, subject=None, text=text, html=None, _client=comm)


def test_claim_and_automatic_client_reply(tmp_path):
    path, comm = str(tmp_path / "relay.db"), StubCommClient()
    store.init_db(path)
    agent = RelayAgent(comm, StubLLM(DraftReply("Hi! How can I help?")), _settings(path))
    agent.handle_message(_message("1", "email", "owner@example.com", "Owner", "CLAIM-123", "owner-conv", comm))
    assert comm.replies[-1]["text"] == CLAIM_SUCCESS

    agent.handle_message(_message("2", "telegram", "client", "Client", "Hi", "client-conv", comm))
    assert comm.replies[-1]["text"] == "Hi! How can I help?"
    client = store.list_clients(path)[0]
    assert client["last_draft_text"] == "Hi! How can I help?"
    assert [item["direction"] for item in store.get_history(path, client["id"], 10)] == ["in", "out"]
    assert not comm.sent


def test_generation_failure_sends_and_stores_fallback(tmp_path):
    path, comm = str(tmp_path / "relay.db"), StubCommClient()
    store.init_db(path); store.claim_owner(path, "email", "owner@example.com", "owner-conv")
    agent = RelayAgent(comm, StubLLM(DraftReply("technical details", "timeout")), _settings(path))
    agent.handle_message(_message("1", "email", "client@example.com", "Client", "Hi", "client-conv", comm))
    assert comm.replies[-1]["text"] == GENERATION_FAILURE_REPLY
    client = store.list_clients(path)[0]
    assert client["last_draft_text"] == GENERATION_FAILURE_REPLY
    assert store.get_history(path, client["id"], 10)[-1]["text"] == GENERATION_FAILURE_REPLY
    assert store.get_client(path, client["id"])["last_error"] == "timeout"
