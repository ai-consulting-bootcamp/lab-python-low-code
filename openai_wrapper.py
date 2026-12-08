"""
Reusable OpenAI chat wrapper with timeout and retry with exponential backoff.

Only temporary errors are retried (rate limit, timeout, connection, 5xx).
Errors that a retry cannot fix (bad key, no access, wrong model, bad request)
are raised immediately, so the caller can report them.
"""

import logging
import time
from typing import Any, Callable, Optional

from openai import (
    APIConnectionError,
    APITimeoutError,
    InternalServerError,
    OpenAI,
    RateLimitError,
)

# Temporary failures: the same request may succeed a moment later.
# APITimeoutError is a subclass of APIConnectionError; both are listed for clarity.
RETRYABLE_ERRORS = (RateLimitError, APITimeoutError, APIConnectionError, InternalServerError)

logger = logging.getLogger("openai_wrapper")


class OpenAIWrapper:
    """Wrapper for OpenAI chat calls with a timeout and retry with exponential backoff."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = "gpt-4o-mini",
        max_retries: int = 3,
        timeout: float = 30.0,
        base_delay: float = 1.0,
        client: Any = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if max_retries < 0:
            raise ValueError(f"max_retries must be 0 or more, got {max_retries}")
        self.model = model
        self.max_retries = max_retries
        self.base_delay = base_delay
        self._sleep = sleep
        # max_retries=0 turns off the SDK's own hidden retries, so this class is the only retry layer.
        self.client = client if client is not None else OpenAI(
            api_key=api_key, timeout=timeout, max_retries=0
        )

    def backoff_delay(self, retry_number: int) -> float:
        """Seconds to wait before retry number 1, 2, 3, ...: base, 2x base, 4x base, ..."""
        return self.base_delay * 2 ** (retry_number - 1)

    def complete(self, prompt: str) -> Any:
        """Send one user prompt and return the raw chat completion, retrying temporary errors."""
        attempt = 0
        while True:
            attempt += 1
            logger.debug(f"API request: model={self.model}, attempt={attempt}, prompt_chars={len(prompt)}")
            started = time.monotonic()
            try:
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[{"role": "user", "content": prompt}],
                )
            except RETRYABLE_ERRORS as e:
                elapsed = time.monotonic() - started
                if attempt > self.max_retries:
                    logger.error(f"  Giving up after {attempt} attempt(s): {type(e).__name__} ({elapsed:.2f}s).")
                    raise
                delay = self.backoff_delay(attempt)
                logger.warning(
                    f"  Retry {attempt}/{self.max_retries} after {type(e).__name__}: "
                    f"waiting {delay:.1f}s (exponential backoff)..."
                )
                self._sleep(delay)
            else:
                logger.debug(f"API response OK in {time.monotonic() - started:.2f}s (attempt {attempt})")
                return response
