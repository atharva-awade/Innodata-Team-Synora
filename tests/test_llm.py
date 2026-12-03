import pytest
from pydantic import BaseModel

from synora.llm import Cassette, LLMRequest, LLMResponse, ModelClient, ReplayMiss, resolve_models


class Answer(BaseModel):
    value: int


class ScriptedClient(ModelClient):
    def __init__(self, cassette, replies):
        super().__init__(cassette)
        self.replies = list(replies)
        self.prompts = []

    def _call(self, request):
        self.prompts.append(request.prompt)
        return LLMResponse(text=self.replies.pop(0), model=request.model, input_tokens=5)


def _request(prompt="hello"):
    return LLMRequest(role="demo", model="m", system="s", prompt=prompt)


def test_request_key_depends_on_every_field():
    assert _request().key() == _request().key()
    assert _request().key() != _request("other").key()
    assert _request().key() != _request().model_copy(update={"seed": 8}).key()


def test_live_run_records_and_replay_answers_offline(tmp_path):
    live = ScriptedClient(Cassette(tmp_path, "live"), ["first"])
    assert live.complete(_request()).text == "first"
    assert live.usage.calls == 1

    replay = ScriptedClient(Cassette(tmp_path, "replay"), [])
    assert replay.complete(_request()).text == "first"
    assert replay.usage.cached == 1
    with pytest.raises(ReplayMiss):
        replay.complete(_request("never asked"))


def test_complete_json_retries_with_the_validation_error(tmp_path):
    client = ScriptedClient(
        Cassette(tmp_path, "live"), ['{"value": "x"}', '```json\n{"value": 3}\n```']
    )
    assert client.complete_json(_request(), Answer) == Answer(value=3)
    assert "did not validate" in client.prompts[1]


def test_resolve_models_prefers_newest_stable(monkeypatch):
    monkeypatch.delenv("SYNORA_MODEL_STRONG", raising=False)
    monkeypatch.delenv("SYNORA_MODEL_FAST", raising=False)
    names = [
        "models/gemini-2.5-pro",
        "models/gemini-3.1-pro",
        "models/gemini-3.5-pro-preview",
        "models/gemini-3.1-flash",
        "models/gemini-3.1-flash-lite",
        "models/gemini-3.1-flash-image",
    ]
    assert resolve_models(names) == {"strong": "gemini-3.1-pro", "fast": "gemini-3.1-flash"}
    monkeypatch.setenv("SYNORA_MODEL_STRONG", "pinned-pro")
    assert resolve_models(names)["strong"] == "pinned-pro"
