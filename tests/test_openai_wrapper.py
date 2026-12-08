"""
Tests for openai_wrapper.OpenAIWrapper: retry, exponential backoff, and no retry for permanent errors.

No network: the OpenAI client is a fake, and sleep() is recorded instead of waited.
"""

import httpx2
import openai
import pytest

from openai_wrapper import OpenAIWrapper
from tests.test_product_generator import fake_client, status_error

_REQUEST = httpx2.Request("POST", "https://api.openai.com/v1/chat/completions")


def make_wrapper(*outcomes, max_retries=3):
    sleeps: list[float] = []
    wrapper = OpenAIWrapper(client=fake_client(*outcomes), model="gpt-4o-mini",
                            max_retries=max_retries, base_delay=1.0, sleep=sleeps.append)
    return wrapper, sleeps


def test_success_first_try_does_not_sleep():
    wrapper, sleeps = make_wrapper("ok")
    response = wrapper.complete("prompt")
    assert response.choices[0].message.content == "ok"
    assert wrapper.client.calls["n"] == 1
    assert sleeps == []


def test_retries_temporary_errors_then_succeeds(caplog):
    wrapper, sleeps = make_wrapper(
        status_error(openai.RateLimitError, 429),
        openai.APITimeoutError(request=_REQUEST),
        "ok",
    )
    assert wrapper.complete("prompt").choices[0].message.content == "ok"
    assert wrapper.client.calls["n"] == 3
    assert sleeps == [1.0, 2.0]                       # exponential backoff
    out = caplog.text
    assert "Retry 1/3 after RateLimitError" in out
    assert "Retry 2/3 after APITimeoutError" in out


def test_gives_up_after_max_retries_and_reraises(caplog):
    wrapper, sleeps = make_wrapper(status_error(openai.InternalServerError, 500), max_retries=3)
    with pytest.raises(openai.InternalServerError):
        wrapper.complete("prompt")
    assert wrapper.client.calls["n"] == 4             # 1 attempt + 3 retries
    assert sleeps == [1.0, 2.0, 4.0]
    assert "Giving up after 4 attempt(s)" in caplog.text


@pytest.mark.parametrize("error", [
    status_error(openai.AuthenticationError, 401),
    status_error(openai.PermissionDeniedError, 403),
    status_error(openai.NotFoundError, 404),
    status_error(openai.BadRequestError, 400),
])
def test_permanent_errors_are_not_retried(error):
    wrapper, sleeps = make_wrapper(error)
    with pytest.raises(type(error)):
        wrapper.complete("prompt")
    assert wrapper.client.calls["n"] == 1
    assert sleeps == []


@pytest.mark.parametrize("error", [
    status_error(openai.RateLimitError, 429),
    status_error(openai.InternalServerError, 503),
    openai.APITimeoutError(request=_REQUEST),
    openai.APIConnectionError(request=_REQUEST),
])
def test_each_temporary_error_is_retried(error):
    wrapper, sleeps = make_wrapper(error, "ok", max_retries=1)
    assert wrapper.complete("prompt").choices[0].message.content == "ok"
    assert sleeps == [1.0]


def test_max_retries_zero_means_single_attempt():
    wrapper, sleeps = make_wrapper(status_error(openai.RateLimitError, 429), max_retries=0)
    with pytest.raises(openai.RateLimitError):
        wrapper.complete("prompt")
    assert wrapper.client.calls["n"] == 1
    assert sleeps == []


def test_negative_max_retries_rejected():
    with pytest.raises(ValueError):
        OpenAIWrapper(client=fake_client("ok"), max_retries=-1)


def test_real_client_has_timeout_and_sdk_retries_disabled():
    wrapper = OpenAIWrapper(api_key="sk-test-not-real", timeout=12.0)   # no network call is made
    assert wrapper.client.max_retries == 0
    assert wrapper.client.timeout == 12.0
