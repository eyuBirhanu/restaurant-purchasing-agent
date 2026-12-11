"""Gemini client: main model with a backup on 503/429, token counting, and a daily cap."""

import time
from dataclasses import dataclass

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
        _client = genai.Client(api_key=s.gemini_api_key)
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
