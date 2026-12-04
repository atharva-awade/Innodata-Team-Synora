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


def test_replay_ignores_pytest_totals_but_nothing_else(tmp_path):
    failure = "E   assert 1 == 2\n{totals}\nImplementation diff:\n+x"
    recorded = _request(failure.format(totals="1 failed, 356 passed in <time>\n"))
    ScriptedClient(Cassette(tmp_path, "live"), ["ruling"]).complete(recorded)

    replay = ScriptedClient(Cassette(tmp_path, "replay"), [])
    assert replay.complete(_request(failure.format(totals=""))).text == "ruling"
    assert replay.complete(_request(failure.format(totals="2 failed, 2446 passed\n"))).text == (
        "ruling"
    )
    with pytest.raises(ReplayMiss):
        replay.complete(_request(failure.format(totals="").replace("2", "3")))

    ScriptedClient(Cassette(tmp_path, "live"), ["last"]).complete(_request("E   boom\n3 failed"))
    assert replay.complete(_request("E   boom")).text == "last"
    assert Cassette(tmp_path, "live").get(_request(failure.format(totals=""))) is None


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


def test_resolve_models_prefers_the_free_tier_pair(monkeypatch):
    monkeypatch.delenv("SYNORA_MODEL_STRONG", raising=False)
    monkeypatch.delenv("SYNORA_MODEL_FAST", raising=False)
    pair = {"strong": "gemini-3.5-flash-lite", "fast": "gemini-3.1-flash-lite"}
    names = ["models/gemini-2.5-pro", *(f"models/{m}" for m in pair.values())]
    assert resolve_models(names) == pair
    monkeypatch.setenv("SYNORA_MODEL_FAST", "pinned-flash")
    assert resolve_models(names) == {**pair, "fast": "pinned-flash"}


def test_thinking_joins_the_key_only_when_set():
    plain = _request()
    assert plain.model_copy(update={"thinking": "high"}).key() != plain.key()
    assert LLMRequest(role="demo", model="m", system="s", prompt="hello", thinking=None).key() == (
        plain.key()
    )


def test_resolve_thinking_defaults_and_overrides(monkeypatch):
    from synora.llm import resolve_thinking

    monkeypatch.delenv("SYNORA_THINKING_STRONG", raising=False)
    monkeypatch.delenv("SYNORA_THINKING_FAST", raising=False)
    assert resolve_thinking() == {"strong": "high"}
    monkeypatch.setenv("SYNORA_THINKING_FAST", "low")
    monkeypatch.setenv("SYNORA_THINKING_STRONG", "")
    assert resolve_thinking() == {"fast": "low"}


def test_retry_after_reads_the_server_hint():
    from synora.llm import _retry_after

    assert _retry_after("429 ... {'@type': 'RetryInfo', 'retryDelay': '31s'}") == 31.0
    assert _retry_after('"retryDelay": "7.5s"') == 7.5
    assert _retry_after("503 overloaded") == 0.0


def test_only_malformed_requests_are_not_retried():
    from synora.llm import _retryable

    class APIError(Exception):
        def __init__(self, code):
            self.code = code

    assert _retryable(APIError(429)) and _retryable(APIError(503))
    assert not _retryable(APIError(400)) and not _retryable(APIError(404))
    assert _retryable(ConnectionResetError(104, "Connection reset by peer"))


def test_overload_is_waited_out_without_spending_attempts(tmp_path, monkeypatch):
    import synora.llm as llm

    class APIError(Exception):
        def __init__(self, code):
            super().__init__(f"{code} UNAVAILABLE")
            self.code = code

    class Models:
        def __init__(self, errors):
            self.errors = list(errors)

        def generate_content(self, **_):
            if self.errors:
                raise self.errors.pop(0)
            return type("R", (), {"text": "ok", "usage_metadata": None})()

    slept = []
    monkeypatch.setattr(llm.time, "sleep", slept.append)
    monkeypatch.setenv("SYNORA_OVERLOAD_PATIENCE", "600")
    client = ModelClient(Cassette(tmp_path, "live"), max_retries=2)
    client._client = type("C", (), {"models": Models([APIError(503)] * 9)})()
    assert client._call(_request()).text == "ok"
    assert sum(slept) <= 600

    client._client = type("C", (), {"models": Models([APIError(503)] * 40)})()
    with pytest.raises(llm.ModelError, match="waiting out overload"):
        client._call(_request())


def test_quota_reset_is_next_pacific_midnight():
    from datetime import UTC, datetime

    from synora.llm import seconds_until_quota_reset

    # 06:30 UTC on 3 Dec is 22:30 PST on 2 Dec: midnight is 1.5 hours away.
    assert seconds_until_quota_reset(datetime(2026, 12, 3, 6, 30, tzinfo=UTC)) == 5460
