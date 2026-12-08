"""Step 6: reusable OpenAI wrapper with retry, timeout and clear errors."""
import logging
import time

from openai import OpenAI, APIError, APIConnectionError, APITimeoutError, RateLimitError

logger = logging.getLogger("openai_wrapper")


class OpenAIWrapper:
    """Wraps OpenAI calls: retries temporary errors with exponential backoff."""

    def __init__(self, api_key=None, model="gpt-4o-mini", max_retries=3, timeout=30, base_url=None):
        # max_retries=0 inside OpenAI: OUR loop does the retrying, so we can log it
        self.client = OpenAI(api_key=api_key, base_url=base_url, timeout=timeout, max_retries=0)
        self.model = model
        self.max_retries = max_retries

    def chat(self, prompt: str):
        """Send one prompt. Retry rate limits, timeouts and network errors."""
        for attempt in range(1, self.max_retries + 1):
            try:
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[{"role": "user", "content": prompt}],
                )
                logger.info(f"API call OK on attempt {attempt}")
                return response
            except (RateLimitError, APITimeoutError, APIConnectionError) as e:
                if attempt < self.max_retries:
                    wait = 2 ** (attempt - 1)  # 1s, 2s, 4s ...
                    logger.warning(
                        f"{type(e).__name__} on attempt {attempt}/{self.max_retries}, retrying in {wait}s"
                    )
                    time.sleep(wait)
                else:
                    logger.error(f"{type(e).__name__}: gave up after {self.max_retries} attempts")
                    raise
            except APIError as e:
                logger.error(
                    f"{type(e).__name__} (status {getattr(e, 'status_code', 'N/A')}): not retrying"
                )
                raise