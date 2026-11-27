"""LLM client: one call to an OpenAI-compatible API, with retries and a fallback.

Providers are given as "provider:model", for example "gemini:gemini-3.5-flash-lite".
Errors worth retrying (rate limits, server errors, timeouts, connection failures)
are retried with exponential backoff, then the fallback model is tried. Other errors,
such as a bad request or a wrong key, are raised at once: retrying cannot fix them.
"""

import random
import time
from collections.abc import Callable

import openai
from openai import OpenAI
from pydantic import BaseModel

from beacon.config import Settings

BASE_URLS = {
    "gemini": "https://generativelanguage.googleapis.com/v1beta/openai/",
    "openrouter": "https://openrouter.ai/api/v1",
    "ollama": None,  # from settings.ollama_base_url
}


class LLMResult(BaseModel):
    """The text of one answer, with the model that wrote it and what it cost."""

    text: str
    model: str
    input_tokens: int
    output_tokens: int  # billed output, including hidden reasoning tokens
    latency_s: float


def make_client(spec: str, settings: Settings) -> tuple[OpenAI, str]:
    """Return a client for the provider in the spec, and the model name.

    The client's own retries are turned off, because `LLM` does the retrying.

    Raises:
        ValueError: if the spec is not "provider:model" with a known provider.
        RuntimeError: if the provider's API key is not set.
    """
    provider, _, model = spec.partition(":")
    if provider not in BASE_URLS or not model:
        raise ValueError(
            f"Bad model spec {spec!r}: expected 'provider:model' with provider in {list(BASE_URLS)}"
        )

    base_url = BASE_URLS[provider]
    if provider == "ollama":
        base_url = settings.ollama_base_url
        api_key = "unused"
    else:
        key = (
            settings.gemini_api_key
            if provider == "gemini"
            else settings.openrouter_api_key
        )
        if key is None:
            raise RuntimeError(f"{provider.upper()}_API_KEY is not set. Add it to .env")
        api_key = key.get_secret_value()

    return OpenAI(base_url=base_url, api_key=api_key, max_retries=0, timeout=60), model


def is_retryable(exc: Exception) -> bool:
    """Return True for errors that may go away: 429, 5xx, timeouts, no connection."""

    if isinstance(exc, openai.APIConnectionError):
        return True
    if isinstance(exc, openai.APIStatusError) and (
        500 <= exc.status_code <= 599 or exc.status_code == 429
    ):
        return True

    return False


def backoff_delay(
    attempt: int, retry_after: float | None = None, base: float = 0.5, cap: float = 8.0
) -> float | None:
    """Return how long to wait before retry number `attempt` (from 0).

    A Retry-After header is followed, unless it is longer than `cap`: then return
    None, which means "don't wait, try the fallback". Without it, the wait doubles
    each time, up to `cap`, plus random jitter of up to half of it.
    """

    if retry_after is not None:
        if retry_after > cap:
            return None
        return retry_after

    d = min(cap, base * 2**attempt)
    jitter = random.uniform(0, d / 2)
    return d + jitter


def retry_after_of(exc: Exception) -> float | None:
    """Return the seconds in the Retry-After header of a provider error, if any."""
    response = getattr(exc, "response", None)
    value = response.headers.get("retry-after") if response is not None else None
    try:
        return float(value) if value is not None else None
    except ValueError:
        return None


class LLM:
    """Calls the primary model, and the fallback when the primary keeps failing."""

    def __init__(
        self,
        settings: Settings,
        attempts: int = 3,
        sleep: Callable[[float], None] = time.sleep,
    ):
        """Prepare the clients. `sleep` can be replaced in tests to avoid waiting."""
        specs = [settings.llm_primary, settings.llm_fallback]
        self._clients = [make_client(s, settings) for s in specs if s]
        self._attempts = attempts
        self._sleep = sleep

    def complete(self, messages: list[dict], **params) -> LLMResult:
        """Return the first answer from the primary model or, if it fails, the fallback.

        Extra params (temperature, max_tokens, ...) are passed to the API.

        Raises:
            The error of the last attempt if every model failed, or at once if the
            error is not retryable.
        """
        last_exc: Exception | None = None

        for client, model in self._clients:
            for attempt in range(self._attempts):
                try:
                    start = time.perf_counter()
                    r = client.chat.completions.create(
                        model=model, messages=messages, **params
                    )
                except Exception as e:
                    if not is_retryable(e):
                        raise
                    last_exc = e
                    retry_after = retry_after_of(e)
                    delay = backoff_delay(attempt, retry_after)
                    if delay is None:
                        break  # Retry-After is too long: try the next model
                    if attempt < self._attempts - 1:  # no wait after the last try
                        self._sleep(delay)

                else:
                    latency = time.perf_counter() - start
                    usage = r.usage
                    tin = usage.prompt_tokens if usage else 0
                    tout = (
                        usage.total_tokens - tin if usage else 0
                    )  # Gemini leaves thinking tokens out of completion_tokens, but bills them.
                    return LLMResult(
                        text=r.choices[0].message.content or "",
                        model=model,
                        input_tokens=tin,
                        output_tokens=tout,
                        latency_s=latency,
                    )

        raise last_exc
