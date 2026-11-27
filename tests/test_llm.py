"""Tests for the LLM client: specs, retries, backoff and the fallback.

The failure tests use real failures, not mocks: a "dead" model points at a local
port where nothing listens, so every call is a genuine connection error. Waiting
between retries is replaced by a function that records the waits, so the tests
run instantly and can count how often the client would have waited.

Tests marked `live` call the real providers in .env (a few short calls). They are
skipped when a key is missing, as in CI. Run only the others with:
    uv run pytest tests/test_llm.py -m "not live"
"""

import httpx
import openai
import pytest

from beacon.config import Settings
from beacon.llm import LLM, backoff_delay, is_retryable, make_client

# A model that can never answer, once ollama_base_url points at port 9.
DEAD = "ollama:nothing-listens-here"
# A prompt with an answer that is easy to check, whichever model replies.
MESSAGES = [{"role": "user", "content": "Reply with the single word: pong"}]
# The request attached to the made-up errors below.
REQUEST = httpx.Request("POST", "http://test")


def error(status: int) -> openai.APIStatusError:
    """Return the error the openai library raises for an HTTP status, such as 429."""
    response = httpx.Response(status, request=REQUEST)
    return openai.APIStatusError(f"status {status}", response=response, body=None)


@pytest.fixture
def dead_settings(settings) -> Settings:
    """Return the real settings, with Ollama on a port where nothing listens.

    The real keys and the fallback stay, so a test can mix a dead model and a live one.
    """
    return settings.model_copy(update={"ollama_base_url": "http://127.0.0.1:9/v1"})


@pytest.fixture
def needs_keys(settings):
    """Skip the test if the keys for the primary and fallback models are missing."""
    if not settings.gemini_api_key or not settings.openrouter_api_key:
        pytest.skip("GEMINI_API_KEY and OPENROUTER_API_KEY are not set")


def test_a_spec_without_a_known_provider_is_rejected(settings):
    """A wrong model spec must fail at startup with a clear error.

    "nope:model" has an unknown provider, and "gemini" has no model. Finding this
    when the client is created is better than at the first user question.
    """
    with pytest.raises(ValueError):
        make_client("nope:model", settings)
    with pytest.raises(ValueError):
        make_client("gemini", settings)


def test_errors_that_may_go_away_are_retried_and_others_are_not():
    """Only errors that can go away by waiting are retried.

    Rate limits (429), server errors (5xx) and connection failures can be temporary.
    A bad request (400), a wrong key (401) or a bug fails the same way every time,
    so retrying would only waste time and quota.
    """
    assert is_retryable(error(429))
    assert is_retryable(error(503))
    assert is_retryable(openai.APIConnectionError(request=REQUEST))
    assert not is_retryable(error(400))
    assert not is_retryable(error(401))
    assert not is_retryable(ValueError("a bug"))


def test_backoff_doubles_and_gives_up_on_a_long_retry_after():
    """The wait doubles each retry, and a provider's Retry-After is followed.

    Random jitter of up to half the wait keeps many clients from retrying at the
    same moment. A Retry-After longer than the cap (8 s) gives None: better to try
    the fallback than to keep the user waiting.
    """
    assert 0.5 <= backoff_delay(0) <= 0.75
    assert 1.0 <= backoff_delay(1) <= 1.5
    assert backoff_delay(0, retry_after=2) == 2
    assert backoff_delay(0, retry_after=60) is None


def test_every_model_down_raises_the_last_error_after_retrying(dead_settings):
    """With every model down, the client retries each one, then raises.

    Two models with two attempts each make four calls and two waits: one between
    the attempts of each model, and none after the last attempt, since nothing
    follows it.
    """
    settings = dead_settings.model_copy(
        update={"llm_primary": DEAD, "llm_fallback": DEAD}
    )
    waits = []
    llm = LLM(settings, attempts=2, sleep=waits.append)
    with pytest.raises(openai.APIConnectionError):
        llm.complete(MESSAGES)
    assert len(waits) == 2


@pytest.mark.live
@pytest.mark.usefixtures("needs_keys")
def test_the_fallback_answers_when_the_primary_is_down(dead_settings):
    """A dead primary must not stop the answer: the fallback replies.

    This is the reason for having a fallback. The result also says which model
    answered, so logs and evals can tell the two apart.
    """
    settings = dead_settings.model_copy(update={"llm_primary": DEAD})
    result = LLM(settings, sleep=lambda s: None).complete(MESSAGES)

    assert "pong" in result.text.lower()
    assert result.model == settings.llm_fallback.partition(":")[2]


@pytest.mark.live
@pytest.mark.usefixtures("needs_keys")
def test_a_bad_request_fails_at_once_without_the_fallback(settings):
    """A bad request is raised at once, without retries or the fallback.

    A model name that does not exist gives 404, which no retry can fix. Trying the
    fallback would hide a configuration mistake, so the error goes to the caller.
    """
    settings = settings.model_copy(update={"llm_primary": "gemini:no-such-model"})
    waits = []

    with pytest.raises(openai.NotFoundError):
        LLM(settings, sleep=waits.append).complete(MESSAGES)
    assert waits == []
