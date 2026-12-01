"""
OpenAI API wrapper with retry logic (Step 6 - optional / advanced).

WHY a wrapper?
  All the "how do I talk to OpenAI" details live in ONE class:
  which model, timeout, how often to retry, how long to wait.
  The rest of the program only calls  wrapper.generate_description(prompt)
  and does not need to know anything about HTTP, retries or the openai package.
  If we ever switch provider or model, only this file changes.

RETRY LOGIC with EXPONENTIAL BACKOFF:
  Some errors are temporary (WiFi hiccup, server overloaded, rate limit).
  Trying again a moment later often works. "Exponential backoff" means the
  waiting time doubles after each failed attempt: 1 s, 2 s, 4 s, ...
  This gives the server time to recover instead of hammering it.

  Other errors will NEVER fix themselves by waiting (wrong API key, model
  does not exist, bad request). Retrying those only wastes time, so they
  are raised immediately.
"""

import logging
import time

from openai import (
    OpenAI,
    APIConnectionError,   # network problem (APITimeoutError is a subclass of it)
    APIStatusError,       # server answered with an error status code
    RateLimitError,       # 429: too many requests
)

# Step 7: this module's own logger. Its messages show "openai_wrapper" as the
# source in the log file, so you can see which module wrote what.
logger = logging.getLogger("openai_wrapper")


def parse_api_response(response) -> str:
    """
    Extract the description text from an OpenAI chat completion response.

    (Moved here from product_generator_refactored.py in Step 6, because reading
    the API response belongs to "talking to the API". The main file imports it
    from here, so test_helpers.py still works unchanged.)

    The starter code just did `response.choices[0].message.content` and
    trusted it. Here we check that there IS a choice and that the content
    is not empty, and raise a ValueError with a clear message otherwise.
    """
    if not getattr(response, "choices", None):
        raise ValueError("API response contains no choices.")

    content = response.choices[0].message.content
    if content is None or not content.strip():
        raise ValueError("API response contains an empty description.")

    return content.strip()


def is_retryable(error: Exception) -> bool:
    """
    Decide if an error is TEMPORARY (worth retrying) or PERMANENT.

    Retry:      network errors + timeouts, 429 rate limit, 5xx server errors
    Don't retry: 401 wrong key, 404 unknown model, 400 bad request, empty answer
    """
    if isinstance(error, (APIConnectionError, RateLimitError)):
        return True
    if isinstance(error, APIStatusError) and error.status_code >= 500:
        return True  # 500, 502, 503 ... = problem on OpenAI's side, often temporary
    return False


class OpenAIWrapper:
    """Wrapper for OpenAI chat calls with timeout, retry logic and exponential backoff."""

    def __init__(self, api_key: str = None, model: str = "gpt-4o-mini",
                 max_attempts: int = 3, timeout: int = 30, base_delay: float = 1.0,
                 client=None, sleep=time.sleep):
        """
        api_key      : OpenAI key (not needed if `client` is given)
        model        : which model to call
        max_attempts : how many tries IN TOTAL per prompt (3 = 1 try + 2 retries)
        timeout      : seconds before a single call gives up (-> APITimeoutError)
        base_delay   : waiting time before the 1st retry; doubles each time
        client       : optional ready-made client. Tests pass a FAKE client here.
        sleep        : function used for waiting. Tests pass a no-op so they don't
                       actually wait (this trick is called "dependency injection").
        """
        # max_retries=0: switch off the openai library's own hidden retries,
        # so all retrying happens HERE, visibly.
        self.client = client or OpenAI(api_key=api_key, timeout=timeout, max_retries=0)
        self.model = model
        self.max_attempts = max_attempts
        self.timeout = timeout
        self.base_delay = base_delay
        self.sleep = sleep
        self.last_attempts = 0  # how many attempts the last call needed (used in error messages)

    def generate_description(self, prompt: str) -> str:
        """
        Send the prompt to the model and return the generated text.

        Temporary errors are retried with exponential backoff.
        If all attempts fail, or the error is permanent, the ORIGINAL error
        is raised, so the caller (generate_description() in the main file)
        can print a precise error message for exactly that error type.
        """
        for attempt in range(1, self.max_attempts + 1):
            self.last_attempts = attempt
            try:
                logger.debug(f"API call attempt {attempt}/{self.max_attempts} (model={self.model})")
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[{"role": "user", "content": prompt}],
                )
                # token usage is useful for cost monitoring (only in the log file)
                usage = getattr(response, "usage", None)
                if usage is not None:
                    logger.debug(f"Tokens used: prompt={getattr(usage, 'prompt_tokens', '?')}, "
                                 f"completion={getattr(usage, 'completion_tokens', '?')}")
                return parse_api_response(response)

            except Exception as error:
                # permanent error -> no retry, pass it on immediately
                if not is_retryable(error):
                    logger.warning(f"  Attempt {attempt}/{self.max_attempts} failed ({type(error).__name__}). "
                                   f"Permanent error - not retrying.")
                    raise
                # temporary error, but no attempts left -> give up and pass it on
                if attempt == self.max_attempts:
                    logger.warning(f"  Attempt {attempt}/{self.max_attempts} failed ({type(error).__name__}). "
                                   f"No attempts left - giving up.")
                    raise

                # temporary error -> wait and try again
                # attempt 1 -> 1 s, attempt 2 -> 2 s, attempt 3 -> 4 s, ...
                wait_seconds = self.base_delay * (2 ** (attempt - 1))
                logger.warning(f"  Attempt {attempt}/{self.max_attempts} failed ({type(error).__name__}). "
                               f"Retrying in {wait_seconds:.0f} s ...")
                self.sleep(wait_seconds)
