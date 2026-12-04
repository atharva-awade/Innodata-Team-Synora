"""Model access with a record-and-replay cassette.

Every request is hashed from its full content (model, system text, prompt,
temperature, seed, schema). A live run stores each response under that hash;
a replay run answers from the cassette alone and fails loudly on a miss, so a
judge can rerun the whole pipeline offline and get the same tasks.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import time
from datetime import UTC, datetime, timedelta
from datetime import time as dtime
from pathlib import Path
from typing import Literal, TypeVar
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field, ValidationError

from synora.ledger import Ledger
from synora.text import strip_totals

T = TypeVar("T", bound=BaseModel)

Mode = Literal["live", "replay"]


class ReplayMiss(RuntimeError):
    pass


class ModelError(RuntimeError):
    pass


class LLMRequest(BaseModel):
    role: str
    model: str
    system: str
    prompt: str
    temperature: float = 0.2
    seed: int | None = 7
    json_schema: dict | None = None
    # Thinking tokens count against this cap, so it leaves room for both.
    max_output_tokens: int = 65536
    thinking: str | None = None

    def key(self) -> str:
        # `thinking` joins the key only when set, so cassettes recorded before it existed
        # still replay.
        fields = self.model_dump(exclude={"thinking"} if self.thinking is None else None)
        canonical = json.dumps(fields, sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:24]


class LLMResponse(BaseModel):
    text: str
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    thinking_tokens: int = 0
    seconds: float = 0.0


def _loose_key(request: LLMRequest) -> str:
    """The request key with pytest count lines and blank lines left out of the prompt."""
    prompt = "\n".join(line for line in strip_totals(request.prompt).splitlines() if line.strip())
    return request.model_copy(update={"prompt": prompt}).key()


class Cassette:
    def __init__(self, folder: Path, mode: Mode):
        self.folder = folder
        self.mode = mode
        folder.mkdir(parents=True, exist_ok=True)

    def _path(self, request: LLMRequest) -> Path:
        return self.folder / f"{request.role}-{request.key()}.json"

    def get(self, request: LLMRequest) -> LLMResponse | None:
        path = self._path(request)
        if path.exists():
            return LLMResponse.model_validate(
                json.loads(path.read_text(encoding="utf-8"))["response"]
            )
        if self.mode == "replay":
            return self._closest(request)
        return None

    def _closest(self, request: LLMRequest) -> LLMResponse | None:
        """A recording that differs from the request only in pytest's count lines.

        Those totals cover the whole suite, so they move when the task image changes
        under a recorded run (more upstream tests pass once `less` is installed) while
        the failure the model was shown stays the same. A replay accepts the recording
        only when exactly one response fits.
        """
        want = _loose_key(request)
        found = set()
        for path in self.folder.glob(f"{request.role}-*.json"):
            record = json.loads(path.read_text(encoding="utf-8"))
            if _loose_key(LLMRequest.model_validate(record["request"])) == want:
                found.add(json.dumps(record["response"], sort_keys=True))
        if len(found) != 1:
            return None
        return LLMResponse.model_validate(json.loads(found.pop()))

    def put(self, request: LLMRequest, response: LLMResponse) -> None:
        record = {"request": request.model_dump(), "response": response.model_dump()}
        self._path(request).write_text(
            json.dumps(record, indent=1, ensure_ascii=False), encoding="utf-8"
        )


class Usage(BaseModel):
    calls: int = 0
    cached: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    thinking_tokens: int = 0
    by_role: dict[str, int] = Field(default_factory=dict)


class ModelClient:
    """Gemini behind a cassette. The API key is read from GEMINI_API_KEY."""

    def __init__(self, cassette: Cassette, ledger: Ledger | None = None, max_retries: int = 8):
        self.cassette = cassette
        self.ledger = ledger
        self.max_retries = max_retries
        self.usage = Usage()
        self._client = None

    def _sdk(self):
        if self._client is None:
            api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
            if not api_key:
                raise ModelError("GEMINI_API_KEY is not set; use --replay to run from a cassette")
            from google import genai
            from google.genai import types

            # Preview models and JSON-schema output are served on v1beta only; the SDK
            # defaults to v1. SYNORA_GEMINI_API_VERSION overrides it.
            version = os.environ.get("SYNORA_GEMINI_API_VERSION", "v1beta")
            self._client = genai.Client(
                api_key=api_key, http_options=types.HttpOptions(api_version=version)
            )
        return self._client

    def _call(self, request: LLMRequest) -> LLMResponse:
        from google.genai import types

        config = types.GenerateContentConfig(
            system_instruction=request.system,
            temperature=request.temperature,
            seed=request.seed,
            max_output_tokens=request.max_output_tokens,
        )
        if request.thinking:
            config.thinking_config = types.ThinkingConfig(thinking_level=request.thinking)
        if request.json_schema is not None:
            config.response_mime_type = "application/json"
            config.response_json_schema = request.json_schema

        delay = 4.0
        waited = False
        overloaded = 0.0
        patience = float(os.environ.get("SYNORA_OVERLOAD_PATIENCE", "1800"))
        attempts = 0
        last: Exception | None = None
        while attempts < self.max_retries:
            started = time.monotonic()
            try:
                result = self._sdk().models.generate_content(
                    model=request.model, contents=request.prompt, config=config
                )
            except Exception as exc:  # the SDK raises several error types
                last = exc
                message = str(exc)
                if "PerDay" in message:
                    # A daily quota does not come back within any sensible backoff. With
                    # SYNORA_WAIT_FOR_QUOTA set, sleep until it resets instead of failing.
                    if not os.environ.get("SYNORA_WAIT_FOR_QUOTA") or waited:
                        raise ModelError(
                            f"daily quota exhausted for {request.model}: {message}"
                        ) from exc
                    waited = True
                    pause = seconds_until_quota_reset()
                    if self.ledger:
                        self.ledger.event(
                            "model", "quota_wait", model=request.model, seconds=round(pause)
                        )
                    attempts += 1
                    time.sleep(pause)
                    continue
                if _retryable(exc):
                    pause = max(delay, _retry_after(message))
                    delay = min(delay * 2, 60)
                    if _overloaded(exc) and overloaded + pause <= patience:
                        # A model at capacity ("high demand") tends to recover within
                        # minutes. Waiting that out, up to SYNORA_OVERLOAD_PATIENCE
                        # seconds, keeps the candidate instead of failing it.
                        overloaded += pause
                    else:
                        attempts += 1
                    time.sleep(pause)
                    continue
                raise ModelError(message) from exc
            text = result.text or ""
            meta = result.usage_metadata
            return LLMResponse(
                text=text,
                model=request.model,
                input_tokens=getattr(meta, "prompt_token_count", 0) or 0,
                output_tokens=getattr(meta, "candidates_token_count", 0) or 0,
                thinking_tokens=getattr(meta, "thoughts_token_count", 0) or 0,
                seconds=round(time.monotonic() - started, 2),
            )
        raise ModelError(
            f"model call failed after {self.max_retries} attempts"
            f" and {round(overloaded)}s waiting out overload: {last}"
        )

    def complete(self, request: LLMRequest) -> LLMResponse:
        cached = self.cassette.get(request)
        if cached is not None:
            self.usage.cached += 1
            return cached
        if self.cassette.mode == "replay":
            raise ReplayMiss(f"no recorded response for {request.role} ({request.key()})")
        response = self._call(request)
        self.cassette.put(request, response)
        self.usage.calls += 1
        self.usage.input_tokens += response.input_tokens
        self.usage.output_tokens += response.output_tokens
        self.usage.thinking_tokens += response.thinking_tokens
        self.usage.by_role[request.role] = self.usage.by_role.get(request.role, 0) + 1
        if self.ledger:
            self.ledger.event(
                "model",
                "call",
                role=request.role,
                model=request.model,
                input_tokens=response.input_tokens,
                output_tokens=response.output_tokens,
                thinking_tokens=response.thinking_tokens,
                seconds=response.seconds,
            )
        return response

    def complete_json(self, request: LLMRequest, model: type[T], attempts: int = 2) -> T:
        """Ask for JSON matching `model`; on a parse failure, retry once with the error."""
        schema_request = request.model_copy(update={"json_schema": model.model_json_schema()})
        current = schema_request
        error = ""
        for attempt in range(attempts):
            text = self.complete(current).text
            try:
                return model.model_validate_json(_strip_fences(text))
            except ValidationError as exc:
                error = str(exc)[:3000]
                current = schema_request.model_copy(
                    update={
                        "prompt": schema_request.prompt
                        + f"\n\nYour previous answer did not validate (attempt {attempt + 1}):\n"
                        + error
                        + "\nReturn corrected JSON only.",
                    }
                )
        raise ModelError(f"{request.role}: response never matched the schema: {error}")


def seconds_until_quota_reset(now: datetime | None = None) -> float:
    """Gemini daily quotas reset at midnight Pacific time; add a minute of slack."""
    pacific = ZoneInfo("America/Los_Angeles")
    now = (now or datetime.now(UTC)).astimezone(pacific)
    midnight = datetime.combine(now.date() + timedelta(days=1), dtime(0), tzinfo=pacific)
    return (midnight - now).total_seconds() + 60


def _retryable(exc: Exception) -> bool:
    """Rate limits, server errors and dropped connections are retried; a request the
    server rejected as malformed (any other 4xx) is not."""
    code = getattr(exc, "code", None)
    if isinstance(code, int):
        return code == 429 or code >= 500
    return True


def _overloaded(exc: Exception) -> bool:
    """The server is up but at capacity, as opposed to rate-limiting this key."""
    return getattr(exc, "code", None) == 503 or "503 UNAVAILABLE" in str(exc)


def _retry_after(message: str) -> float:
    """The server's own retryDelay hint, in seconds, capped at two minutes."""
    match = re.search(r"retryDelay['\"]?:\s*['\"](\d+(?:\.\d+)?)s", message)
    return min(float(match.group(1)), 120.0) if match else 0.0


def _strip_fences(text: str) -> str:
    match = re.search(r"```(?:json)?\s*(.*?)```", text, re.DOTALL)
    return match.group(1) if match else text


# The pair the shipped runs used. A free-tier key lists Pro models it cannot call
# (they answer 404 or have no quota), so this pair wins whenever the key lists it.
FREE_TIER = {"strong": "gemini-3.5-flash-lite", "fast": "gemini-3.1-flash-lite"}


def resolve_models(available: list[str]) -> dict[str, str]:
    """Models per tier: pinned, else the free-tier pair, else the newest Pro and Flash."""

    def version(name: str) -> tuple:
        numbers = re.findall(r"(\d+(?:\.\d+)?)", name)
        return tuple(float(n) for n in numbers[:1]) or (0.0,)

    def best(tier: str) -> str | None:
        names = [
            n.removeprefix("models/")
            for n in available
            if tier in n
            and "gemini" in n
            and not any(x in n for x in ("tts", "image", "audio", "live", "embedding", "lite"))
        ]
        stable = [n for n in names if "preview" not in n and "exp" not in n] or names
        return max(stable, key=version) if stable else None

    listed = {n.removeprefix("models/") for n in available}
    default = FREE_TIER if set(FREE_TIER.values()) <= listed else {}
    strong = os.environ.get("SYNORA_MODEL_STRONG") or default.get("strong") or best("pro")
    fast = os.environ.get("SYNORA_MODEL_FAST") or default.get("fast") or best("flash") or strong
    if not strong:
        raise ModelError("could not find a Gemini Pro model; set SYNORA_MODEL_STRONG")
    return {"strong": strong, "fast": fast}


def resolve_thinking() -> dict[str, str]:
    """Thinking level per tier. Lite models think only when asked, so the authors ask."""
    levels = {
        "strong": os.environ.get("SYNORA_THINKING_STRONG", "high"),
        "fast": os.environ.get("SYNORA_THINKING_FAST", ""),
    }
    return {tier: level for tier, level in levels.items() if level}
