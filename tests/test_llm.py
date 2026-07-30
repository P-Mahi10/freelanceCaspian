from types import SimpleNamespace
from relay.llm import RelayLLM
from relay.profile import Profile


class FakeModels:
    def __init__(self, responses): self.responses, self.calls = responses, 0
    def generate_content(self, model, contents):
        self.last_contents = contents
        response = self.responses[self.calls]; self.calls += 1
        if isinstance(response, Exception): raise response
        return SimpleNamespace(text=response)
class FakeClient:
    def __init__(self, responses): self.models = FakeModels(responses)


def test_returns_plain_text_draft_with_profile_context():
    fake = FakeClient(["Thanks for reaching out."])
    result = RelayLLM(client=fake, sleep_fn=lambda _: None).draft_reply([], "Hi", Profile(business="Studio", services="Websites", tone="Friendly", portfolio="example.com"))
    assert result.draft == "Thanks for reaching out."
    assert result.error is None
    prompt = fake.models.calls and fake.models.last_contents
    assert "Business:\nStudio" in prompt
    assert "Services:\nWebsites" in prompt
    assert "Tone:\nFriendly" in prompt
    assert "Portfolio:\nexample.com" in prompt


def test_failure_returns_short_explanation():
    result = RelayLLM(client=FakeClient([RuntimeError("bad request")]), sleep_fn=lambda _: None).draft_reply([], "Hi", Profile())
    assert result.error == "bad request"
    assert result.draft.startswith("Draft unavailable:")
