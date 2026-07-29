from relay import store
from relay.commands import handle_owner_command


class StubCommClient:
    def __init__(self):
        self.sent: list[dict] = []

    def send_message(self, conversation_id, text=None, blocks=None):
        self.sent.append(
            {
                "conversation_id": conversation_id,
                "text": text,
                "blocks": blocks,
            }
        )


def _seed_clients(db_path: str):
    c1, _ = store.get_or_create_client(
        db_path,
        channel="email",
        address="a@example.com",
        conversation_id="conv-a",
        display_name="A",
    )
    c2, _ = store.get_or_create_client(
        db_path,
        channel="telegram",
        address="b",
        conversation_id="conv-b",
        display_name="B",
    )
    store.update_client_draft(db_path, c1["id"], "Draft for A", 0.9, "good")
    store.update_client_draft(db_path, c2["id"], "Draft for B", 0.6, "ok")
    store.log_message(db_path, c1["id"], "in", "Hello A")
    store.log_message(db_path, c1["id"], "out", "Reply A")
    return c1, c2


def test_list_send_reply_history_and_bounds(tmp_path):
    db_path = str(tmp_path / "relay.db")
    store.init_db(db_path)
    _seed_clients(db_path)
    comm = StubCommClient()

    list_text = handle_owner_command("list", comm, db_path)
    assert "1." in list_text
    assert "2." in list_text

    out_of_range = handle_owner_command("send 99", comm, db_path)
    assert "out of range" in out_of_range.lower()
    assert len(comm.sent) == 0

    send_ok = handle_owner_command("send 1", comm, db_path)
    assert "Sent draft" in send_ok
    assert len(comm.sent) == 1
    assert comm.sent[0]["conversation_id"] == "conv-a"
    assert comm.sent[0]["text"] == "Draft for A"

    reply_ok = handle_owner_command("reply 2 Custom override", comm, db_path)
    assert "custom reply" in reply_ok.lower()
    assert len(comm.sent) == 2
    assert comm.sent[1]["conversation_id"] == "conv-b"
    assert comm.sent[1]["text"] == "Custom override"

    history_text = handle_owner_command("history 1", comm, db_path)
    assert "History for client 1" in history_text
    assert "in:" in history_text
