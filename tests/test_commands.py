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
    store.update_client_draft(db_path, c1["id"], "Draft for A")
    store.update_client_draft(db_path, c2["id"], "Draft for B")
    store.log_message(db_path, c1["id"], "in", "Hello A")
    store.log_message(db_path, c1["id"], "out", "Reply A")
    return c1, c2


def test_list_view_reply_history_and_bounds(tmp_path):
    db_path = str(tmp_path / "relay.db")
    store.init_db(db_path)
    _seed_clients(db_path)
    comm = StubCommClient()

    list_text = handle_owner_command("list", comm, db_path)
    assert '1. A\n   email\n   Last: "Hello A"' in list_text
    assert '2. B\n   telegram' in list_text

    out_of_range = handle_owner_command("view 99", comm, db_path)
    assert "out of range" in out_of_range.lower()
    assert len(comm.sent) == 0

    view_text = handle_owner_command("view 1", comm, db_path)
    assert "Client 1: A" in view_text
    assert "Channel: email" in view_text
    assert "Address: a@example.com" in view_text
    assert "Last incoming: Hello A" in view_text
    assert "Last AI reply: Draft for A" in view_text
    assert "- in: Hello A" in view_text
    assert "- out: Reply A" in view_text

    reply_ok = handle_owner_command("reply 2 Custom override", comm, db_path)
    assert "custom reply" in reply_ok.lower()
    assert len(comm.sent) == 1
    assert comm.sent[0]["conversation_id"] == "conv-b"
    assert comm.sent[0]["text"] == "Custom override"

    history_text = handle_owner_command("history 1", comm, db_path)
    assert "History for client 1" in history_text
    assert "in:" in history_text


def test_profile_commands(tmp_path):
    db_path = str(tmp_path / "relay.db")
    store.init_db(db_path)
    comm = StubCommClient()

    assert "Service Provider" in handle_owner_command("profile", comm, db_path)
    assert handle_owner_command("set business AI & Full Stack Developer", comm, db_path) == "Business updated successfully."
    assert handle_owner_command("set services AI agents, Web Development", comm, db_path) == "Services updated successfully."
    assert handle_owner_command("set tone Friendly but professional", comm, db_path) == "Tone updated successfully."
    assert handle_owner_command("set portfolio https://github.com/example", comm, db_path) == "Portfolio updated successfully."

    profile = handle_owner_command("profile", comm, db_path)
    assert "AI & Full Stack Developer" in profile
    assert "AI agents, Web Development" in profile
    assert "Friendly but professional" in profile
    assert "https://github.com/example" in profile
