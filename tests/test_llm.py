from types import SimpleNamespace
from relay.llm import RelayLLM


class FakeModels:
    def __init__(self, responses): self.responses, self.calls = responses, 0
    def generate_content(self, model, contents):
        response = self.responses[self.calls]; self.calls += 1
        if isinstance(response, Exception): raise response
        return SimpleNamespace(text=response)
class FakeClient:
    def __init__(self, responses): self.models = FakeModels(responses)


def test_returns_plain_text_draft():
    result = RelayLLM(client=FakeClient(["Thanks for reaching out."]), sleep_fn=lambda _: None).draft_reply([], "Hi")
    assert result.draft == "Thanks for reaching out."
    assert result.error is None


def test_failure_returns_short_explanation():
    result = RelayLLM(client=FakeClient([RuntimeError("bad request")]), sleep_fn=lambda _: None).draft_reply([], "Hi")
    assert result.error == "bad request"
    assert result.draft.startswith("Draft unavailable:")
