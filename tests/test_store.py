from relay import store


def test_claim_owner_is_idempotent(tmp_path):
    db_path = str(tmp_path / "relay.db")
    store.init_db(db_path)

    first = store.claim_owner(db_path, "email", "owner@example.com", "conv-owner")
    second = store.claim_owner(db_path, "telegram", "other@example.com", "conv-other")

    owner = store.get_owner(db_path)

    assert first is True
    assert second is False
    assert owner is not None
    assert owner["channel"] == "email"
    assert owner["address"] == "owner@example.com"


def test_get_or_create_client_dedupes_channel_address(tmp_path):
    db_path = str(tmp_path / "relay.db")
    store.init_db(db_path)

    c1, is_new_1 = store.get_or_create_client(
        db_path,
        channel="telegram",
        address="client-a",
        conversation_id="conv-1",
        display_name="Client A",
    )
    c2, is_new_2 = store.get_or_create_client(
        db_path,
        channel="telegram",
        address="client-a",
        conversation_id="conv-2",
        display_name="Client A Updated",
    )

    assert c1 is not None
    assert c2 is not None
    assert is_new_1 is True
    assert is_new_2 is False
    assert c1["id"] == c2["id"]
    assert c2["conversation_id"] == "conv-2"


def test_get_client_by_index_bounds(tmp_path):
    db_path = str(tmp_path / "relay.db")
    store.init_db(db_path)

    c1, _ = store.get_or_create_client(
        db_path,
        channel="email",
        address="one@example.com",
        conversation_id="conv-1",
        display_name="One",
    )
    c2, _ = store.get_or_create_client(
        db_path,
        channel="email",
        address="two@example.com",
        conversation_id="conv-2",
        display_name="Two",
    )

    assert c1 is not None
    assert c2 is not None

    assert store.get_client_by_index(db_path, 0) is None
    assert store.get_client_by_index(db_path, 1)["id"] == c1["id"]
    assert store.get_client_by_index(db_path, 2)["id"] == c2["id"]
    assert store.get_client_by_index(db_path, 3) is None


def test_owner_conversation_id_can_be_updated(tmp_path):
    db_path = str(tmp_path / "relay.db")
    store.init_db(db_path)
    store.claim_owner(db_path, "email", "owner@example.com", "old-conversation")

    assert store.update_owner_conversation_id(db_path, "new-conversation") is True
    assert store.get_owner(db_path)["conversation_id"] == "new-conversation"


def test_profile_defaults_and_updates(tmp_path):
    db_path = str(tmp_path / "relay.db")
    store.init_db(db_path)

    assert store.get_profile(db_path).business == "Service Provider"
    assert store.update_profile(db_path, "tone", "Warm") is True
    assert store.get_profile(db_path).tone == "Warm"
