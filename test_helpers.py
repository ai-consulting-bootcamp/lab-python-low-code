"""
test_helpers.py - tests for product_generator_refactored.py that cost nothing.

No API key, no API calls, no dataset download. This only works since Step 4:
  - main() is behind `if __name__ == "__main__":`, so importing the file runs nothing.
  - client is a parameter, so I can pass in a fake client instead of the real OpenAI one.

Step 5 tests: each one causes an error on purpose and checks that
  (1) the program does not crash, and
  (2) the message says "ERROR in <function>()" with WHERE and a Suggestion.

Run:  python test_helpers.py
"""

import contextlib
import io
import json
import os
import tempfile
from pathlib import Path
from types import SimpleNamespace

import httpx2 as httpx  # the HTTP library my openai version uses; needed to build fake API errors
from openai import APIConnectionError, AuthenticationError

import product_generator_refactored as pg

FAKE_REQUEST = httpx.Request("POST", "https://api.openai.com/v1/chat/completions")
GOOD_REPLY = '{"title": "Navy Shirt", "description": "A shirt.", "features": ["Cotton"], "keywords": "shirt, navy"}'


class FakeClient:
    """Looks like the OpenAI client to my code. Returns a fixed reply, or raises a fixed error."""

    def __init__(self, reply: str = GOOD_REPLY, error: Exception = None):
        self.calls = 0
        self.reply, self.error = reply, error
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def create(self, **kwargs):
        self.calls += 1
        if self.error is not None:
            raise self.error
        message = SimpleNamespace(content=self.reply)
        return SimpleNamespace(choices=[SimpleNamespace(message=message)], usage=SimpleNamespace(total_tokens=42))


def run_and_capture(function, *args, **kwargs):
    """Run a function and return (its result OR the error it raised, everything it printed)."""
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        try:
            result = function(*args, **kwargs)
        except Exception as e:  # in a test I want to look at the error, not crash
            result = e
    return result, output.getvalue()


def check(condition: bool, message: str, printed: str = "") -> None:
    """Print ✓ if the condition is true; otherwise stop and show what was printed."""
    assert condition, f"FAILED: {message}\n--- printed ---\n{printed}"
    print(f"✓ {message}")


pg.time.sleep = lambda seconds: None  # don't really wait between retries in the tests

shirt = pg.validate_product_data({"id": 15970, "name": "Turtle Check Men Navy Blue Shirt",
                                  "category": "Apparel > Topwear > Shirts",
                                  "image_path": "product_images/15970.jpg"})

print("--- Step 3 + 4: helpers and the happy path ---")
pg.check_helpers()

fake = FakeClient()
result = pg.generate_product_listing(shirt, client=fake)
check(result["status"] == "success" and result["listing"]["title"] == "Navy Shirt" and fake.calls == 1,
      "generate_product_listing() works with a fake client (no API call)")

print("\n--- Step 5: input errors ---")
broken = shirt.model_copy(update={"id": "broken", "image_path": "product_images/does_not_exist.jpg"})
result, printed = run_and_capture(pg.generate_product_listing, broken, client=None)
check(result["status"] == "error" and "ERROR in encode_image_to_base64(): FileNotFoundError" in printed
      and "Product broken" in printed and "Suggestion:" in printed,
      "Missing image: error result, shows the function, the product and a suggestion", printed)

no_image = shirt.model_copy(update={"id": "no-image", "image_path": None})
result, printed = run_and_capture(pg.generate_product_listing, no_image, client=None)
check(result["status"] == "error" and "ERROR in image_to_data_url(): ValueError" in printed,
      "Product without image_path: clear ValueError instead of a confusing TypeError", printed)

error, printed = run_and_capture(pg.load_json_file, "test_data/missing.json")
check(isinstance(error, FileNotFoundError) and "ERROR in load_json_file(): FileNotFoundError" in printed
      and "current directory" in printed,
      "Missing file: shows the file path and the current directory", printed)

error, printed = run_and_capture(pg.load_json_file, "test_data/malformed.json")
check(isinstance(error, json.JSONDecodeError) and "ERROR in load_json_file(): JSONDecodeError" in printed
      and "line 6, column 7" in printed,
      "Invalid JSON file: shows the line and column of the mistake", printed)

products, printed = run_and_capture(pg.load_products_file, "test_data/invalid_products.json")
check(len(products) == 1 and printed.count("ERROR in validate_product_data(): ValidationError") == 3
      and "id: BAD-1" in printed and "- name: Field required" in printed and "- colour:" in printed,
      "Invalid products: the good one is kept, each bad one shows its id and which fields are wrong", printed)

print("\n--- Step 5: bad replies from the model ---")
result, printed = run_and_capture(pg.generate_product_listing, shirt, client=FakeClient('{"title": "T",'))
check(result["status"] == "error" and "ERROR in parse_listing_json(): JSONDecodeError" in printed
      and "API reply line 1" in printed,
      "Broken JSON reply: shows where in the reply", printed)

result, printed = run_and_capture(pg.generate_product_listing, shirt,
                                  client=FakeClient('{"title": "T", "description": "D", "features": "abc", "keywords": "k"}'))
check(result["status"] == "error" and "ValidationError" in printed and "- features:" in printed,
      "Reply with 'features' as text: caught, and the message names the 'features' field", printed)

result, printed = run_and_capture(pg.generate_product_listing, shirt, client=FakeClient("[1, 2]"))
check(result["status"] == "error" and "API reply has the wrong structure" in printed,
      "Reply that is a JSON list: error result instead of crashing the batch", printed)

result, printed = run_and_capture(pg.generate_product_listing, shirt, client=FakeClient(""))
check(result["status"] == "error" and "ERROR in parse_api_response(): ValueError" in printed,
      "Empty reply: shows it happened in parse_api_response()", printed)

print("\n--- Step 5: API and network errors ---")
fake = FakeClient(error=APIConnectionError(message="Connection error: no internet", request=FAKE_REQUEST))
result, printed = run_and_capture(pg.generate_product_listing, shirt, client=fake)
check(result["status"] == "error" and fake.calls == 3 and "gave up after 3 attempts" in printed
      and "Connection error: no internet" in printed and printed.count("WARNING in call_openai()") == 2,
      "Network error: retried 3 times, then shows the REAL message (it was lost in my original code)", printed)

auth_error = AuthenticationError(message="Incorrect API key provided", body=None,
                                 response=httpx.Response(401, request=FAKE_REQUEST))
fake = FakeClient(error=auth_error)
error, printed = run_and_capture(pg.process_products, [shirt, shirt, shirt], client=fake, delay=0)
check(isinstance(error, AuthenticationError) and fake.calls == 1 and "status code 401" in printed,
      "Wrong API key: the batch stops after the first product instead of failing all of them", printed)

real_load_dotenv = pg.load_dotenv
pg.load_dotenv = lambda: None             # don't read my real .env file in this test
saved_key = os.environ.pop("OPENAI_API_KEY", None)
error, printed = run_and_capture(pg.create_client)
pg.load_dotenv = real_load_dotenv
if saved_key is not None:
    os.environ["OPENAI_API_KEY"] = saved_key
check(isinstance(error, ValueError) and "ERROR in create_client(): ValueError" in printed and ".env" in printed,
      "Missing API key: says which function and how to fix it", printed)

print("\n--- Step 5: saving ---")
with tempfile.TemporaryDirectory() as folder:
    blocked = Path(folder) / "results.csv"
    blocked.mkdir()                       # a FOLDER with the CSV's name: cannot be written (like open in Excel)
    error, printed = run_and_capture(pg.save_results, [], json_path=str(Path(folder) / "results.json"),
                                     csv_path=str(blocked))
    check(isinstance(error, OSError) and "ERROR in save_results()" in printed
          and (Path(folder) / "results.json").exists(),
          "CSV cannot be saved: clear error, and the JSON with all results is still saved", printed)

print("\nAll tests passed.")
