"""Gemini client: main model with a backup on 503/429, token counting, and a daily cap."""

import time
from dataclasses import dataclass
from types import SimpleNamespace

from google import genai
from google.genai import errors as genai_errors
from google.genai import types

from app.core.config import get_settings


class AIUnavailable(Exception):
    pass


@dataclass
class AIResult:
    response: types.GenerateContentResponse
    model: str
    input_tokens: int
    output_tokens: int
    ms: int


_client: genai.Client | None = None


def client() -> genai.Client:
    global _client
    s = get_settings()
    if not s.gemini_api_key:
        raise AIUnavailable("The Gemini API key is not configured.")
    if _client is None:
        # 30 s per request: a stuck call moves on to the backup model instead of hanging.
        _client = genai.Client(
            api_key=s.gemini_api_key, http_options=types.HttpOptions(timeout=30_000)
        )
    return _client


def generate(contents, config: types.GenerateContentConfig, reasoning: bool = False) -> AIResult:
    s = get_settings()
    models = [s.gemini_reasoning_model] if reasoning else []
    models += [s.gemini_model, s.gemini_fallback_model]
    last_error: Exception | None = None
    for model in models:
        for attempt in range(2):
            started = time.perf_counter()
            try:
                response = client().models.generate_content(
                    model=model, contents=contents, config=config
                )
            except genai_errors.APIError as exc:
                last_error = exc
                if exc.code in (429, 500, 503) and attempt == 0 and exc.code != 429:
                    time.sleep(1.5)
                    continue
                break  # try the next model
            usage = response.usage_metadata
            return AIResult(
                response=response,
                model=model,
                input_tokens=(usage.prompt_token_count or 0) if usage else 0,
                output_tokens=(usage.candidates_token_count or 0) if usage else 0,
                ms=int((time.perf_counter() - started) * 1000),
            )
    raise AIUnavailable(f"Gemini is unavailable right now ({last_error}).")


def generate_stream(contents, config: types.GenerateContentConfig, on_text) -> AIResult:
    """Like generate(), but streams: on_text(delta) is called with each piece of answer text as
    Gemini writes it. Tool calls are collected and returned exactly as the model sent them (their
    signatures must go back unchanged). Falls back to the backup model only if nothing was
    streamed yet, so the person never sees two half answers."""
    s = get_settings()
    last_error: Exception | None = None
    for model in (s.gemini_model, s.gemini_fallback_model):
        started = time.perf_counter()
        parts: list[types.Part] = []
        text, usage, streamed = "", None, False
        try:
            for chunk in client().models.generate_content_stream(
                model=model, contents=contents, config=config
            ):
                usage = chunk.usage_metadata or usage
                content = chunk.candidates[0].content if chunk.candidates else None
                for part in (content.parts or []) if content else []:
                    parts.append(part)
                    if part.text and not part.thought:
                        streamed = True
                        text += part.text
                        on_text(part.text)
        except genai_errors.APIError as exc:
            last_error = exc
            if streamed:
                raise AIUnavailable("The AI model stopped mid-answer. Please try again.") from exc
            continue
        calls = [p.function_call for p in parts if p.function_call]
        response = SimpleNamespace(
            function_calls=calls or None,
            text=text,
            candidates=[SimpleNamespace(content=types.Content(role="model", parts=parts))],
        )
        return AIResult(
            response=response,  # type: ignore[arg-type]
            model=model,
            input_tokens=(usage.prompt_token_count or 0) if usage else 0,
            output_tokens=(usage.candidates_token_count or 0) if usage else 0,
            ms=int((time.perf_counter() - started) * 1000),
        )
    raise AIUnavailable(f"Gemini is unavailable right now ({last_error}).")
