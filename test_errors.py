"""
Step 4-6 checkpoint: test error handling + retry logic WITHOUT real API failures.

We use a FAKE client that behaves like the OpenAI client, but raises chosen
errors for chosen products. It is wrapped in our real OpenAIWrapper, so the
real retry logic runs. This way we can test every error type (network, rate
limit, server error, wrong key, empty answer) without waiting for a real
outage and without spending money.

The wrapper gets `sleep=no_wait`, so the tests don't really wait 1 s, 2 s ...
(the messages still say how long the real program WOULD wait).

Run with:  python test_errors.py
"""

import os
import tempfile
from types import SimpleNamespace

import httpx2  # the HTTP library the openai package uses internally (installed with openai)
import openai

import product_generator_refactored as gen
from openai_wrapper import OpenAIWrapper

# Step 7: the program now uses logging instead of print(). Without this line
# the INFO/WARNING messages would not be shown. log_dir=None -> console only, no log file.
gen.setup_logging(log_dir=None)


# -----------------------------------------------------------------------------
# Build REAL OpenAI exception objects (they need a fake HTTP request/response)
# -----------------------------------------------------------------------------
FAKE_REQUEST = httpx2.Request("POST", "https://api.openai.com/v1/chat/completions")

def connection_error():
    return openai.APIConnectionError(request=FAKE_REQUEST)

def timeout_error():
    return openai.APITimeoutError(request=FAKE_REQUEST)

def status_error(error_class, status_code, text):
    response = httpx2.Response(status_code, request=FAKE_REQUEST)
    return error_class(text, response=response, body=None)


# -----------------------------------------------------------------------------
# Fake client: client.chat.completions.create(...) like the real one
# -----------------------------------------------------------------------------
class FakeCompletions:
    def __init__(self, errors_by_product):
        # errors_by_product: {"Smart Watch": [error, error, ...]}
        # Each call for that product uses up the next item of its list.
        # When the list is empty, the call succeeds.
        # Use "EMPTY" as an item to simulate an empty answer.
        self.errors_by_product = {name: list(errs) for name, errs in errors_by_product.items()}
        self.calls = 0

    def create(self, model, messages):
        self.calls += 1
        prompt = messages[0]["content"]
        for name, errors in self.errors_by_product.items():
            if f"Name: {name}" in prompt and errors:
                error = errors.pop(0)
                if error == "EMPTY":
                    return self._response("")
                raise error                       # simulate the API error
        return self._response(f"Fake description (call #{self.calls})")

    @staticmethod
    def _response(content):
        message = SimpleNamespace(content=content)
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])


def no_wait(seconds):
    """Replacement for time.sleep() in tests: don't actually wait."""
    pass


def wrapped_fake(errors_by_product):
    """Our REAL OpenAIWrapper (with real retry logic) around a FAKE client."""
    fake = SimpleNamespace(chat=SimpleNamespace(completions=FakeCompletions(errors_by_product)))
    return OpenAIWrapper(client=fake, max_attempts=3, base_delay=1.0, sleep=no_wait)


def section(title):
    print("\n" + "=" * 70)
    print(title)
    print("=" * 70)


products = gen.load_and_validate_products("data/products.json")  # 3 valid products


# --- temporary errors: the retry logic should fix them ----------------------
section("A) Short WiFi hiccup on Smart Watch (fails once) -> retry succeeds")
results = gen.process_products(products, wrapped_fake({"Smart Watch": [connection_error()]}))
print(f"-> results kept: {[r['product_id'] for r in results]} (expected: P001, P002, P003)")

section("B) Timeout twice on Headphones -> 3rd attempt succeeds")
gen.process_products(products, wrapped_fake(
    {"Wireless Bluetooth Headphones": [timeout_error(), timeout_error()]}))

section("C) Server error 500 once on Laptop Stand -> retry succeeds")
gen.process_products(products, wrapped_fake(
    {"Laptop Stand": [status_error(openai.InternalServerError, 500, "Internal server error")]}))

# --- temporary errors that don't go away: give up after 3 attempts ----------
section("D) WiFi down for Smart Watch (fails 3x) -> skipped after 3 attempts, others kept")
results = gen.process_products(products, wrapped_fake(
    {"Smart Watch": [connection_error(), connection_error(), connection_error()]}))
print(f"-> results kept: {[r['product_id'] for r in results]} (expected: P001, P003)")

section("E) Rate limit (429) 3x on Laptop Stand -> skipped after 3 attempts")
rate = lambda: status_error(openai.RateLimitError, 429, "Rate limit reached for gpt-4o-mini")
gen.process_products(products, wrapped_fake({"Laptop Stand": [rate(), rate(), rate()]}))

# --- permanent errors: NO retry ---------------------------------------------
section("F) Empty answer on Smart Watch -> no retry, skipped")
gen.process_products(products, wrapped_fake({"Smart Watch": ["EMPTY"]}))

section("G) Wrong API key (401) -> no retry, whole batch stops")
gen.process_products(products, wrapped_fake(
    {"Wireless Bluetooth Headphones": [status_error(openai.AuthenticationError, 401, "Incorrect API key provided")]}))

section("H) Model does not exist (404) -> no retry")
gen.process_products(products[:1], wrapped_fake(
    {"Wireless Bluetooth Headphones": [status_error(openai.NotFoundError, 404, "The model 'gpt-99' does not exist")]}))

# --- file error -------------------------------------------------------------
section("I) save_results() into a folder that does not exist")
try:
    gen.save_results([{"x": 1}], os.path.join(tempfile.gettempdir(), "no_such_folder", "out.json"))
except OSError as e:
    print(f"-> OK: {type(e).__name__} was shown and re-raised")

print("\nAll error tests finished.")
