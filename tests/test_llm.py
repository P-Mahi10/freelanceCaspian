from types import SimpleNamespace

from relay.llm import RelayLLM


class _FakeModels:
    def __init__(self, text: str):
        self._text = text

    def generate_content(self, model: str, contents: str):
        return SimpleNamespace(text=self._text)


class _FakeClient:
    def __init__(self, text: str):
        self.models = _FakeModels(text)


def test_draft_reply_parses_valid_json():
    fake = _FakeClient('{"draft":"Thanks for the update.","confidence":0.82,"reason":"Clear request"}')
    llm = RelayLLM(model="gemini-2.5-flash", client=fake)

    result = llm.draft_reply(client_history=[{"direction": "in", "text": "Hello"}], new_message="Need pricing")

    assert result.draft == "Thanks for the update."
    assert result.confidence == 0.82
    assert result.reason == "Clear request"


def test_draft_reply_falls_back_on_malformed_json():
    fake = _FakeClient("This is not JSON at all")
    llm = RelayLLM(model="gemini-2.5-flash", client=fake)

    result = llm.draft_reply(client_history=[], new_message="Hello")

    assert result.draft == "This is not JSON at all"
    assert result.confidence == 0.0
    assert "Malformed" in result.reason
