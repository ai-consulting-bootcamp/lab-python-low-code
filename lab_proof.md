# Lab Proof: M2.02 Python for Low Code, Refactoring with AI

> Status: **complete**. All core steps (1–5) and optional steps (6–7) are done.

## 1. Lab goal and artifact changed

**Goal:** Refactor a monolithic product-description generator into small helper functions. Separate validation, API calls and processing. Make every error show **what** failed, **where** it failed and **how to fix it**, instead of failing silently.

**Path chosen:** Path 2, refactor the provided starter code.

| File | Purpose |
|---|---|
| [`starter_code.py`](./starter_code.py) | Original messy code, kept unchanged as the "before" |
| [`product_generator_refactored.py`](./product_generator_refactored.py) | Refactored code (the "after") |
| [`refactoring_checklist.md`](./refactoring_checklist.md) | Step 1 analysis: issues found and their priority |
| [`products.json`](./products.json) | Valid sample data (3 products) |
| [`invalid_products.json`](./invalid_products.json) | 1 valid product and 3 invalid ones (negative price, missing `name`, non-numeric price) |
| [`malformed.json`](./malformed.json) | Broken JSON syntax (trailing comma) |
| [`openai_wrapper.py`](./openai_wrapper.py) | Reusable `OpenAIWrapper` class: timeout, retry with exponential backoff (Step 6) |
| [`tests/`](./tests/) | `pytest` suite: 46 generator tests (5 of them for logging) and 14 wrapper tests |
| [`logs/sample_run.log`](./logs/sample_run.log) | Log file from a real run on `invalid_products.json` (Step 7) |
| [`requirements.txt`](./requirements.txt) | Dependencies |

## 2. Progress by step

| Step | Status | Evidence |
|---|---|---|
| 1. Analyze the starter code | ✅ Done | [`refactoring_checklist.md`](./refactoring_checklist.md): 10 issues found and prioritized |
| 2. Create helper functions | ✅ Done | `format_error()`, `load_json_file()`, `validate_product_data()`, `create_product_prompt()`, `parse_api_response()`, `format_output()` (see runs below) |
| 3. Modularize functions | ✅ Done | 6 single-purpose functions plus `main()`; 7 runs (see below) |
| 4. Add error handling | ✅ Done | 8 OpenAI error types simulated and 2 triggered on the real API; run-level errors stop the run (see below) |
| 5. Test the refactored code | ✅ Done | [`tests/test_product_generator.py`](./tests/test_product_generator.py): **41 passed**, no API key, no network |
| 6. OpenAI API wrapper (optional) | ✅ Done | [`openai_wrapper.py`](./openai_wrapper.py), 14 new tests (**55 passed** in total), a real timeout retried against the live API |
| 7. Logging (optional) | ✅ Done | [`logs/sample_run.log`](./logs/sample_run.log) from a real run, 5 new logging tests (**60 passed** in total) |

### Step 1: Before the refactor (baseline)

When the starter code is given a missing file or a malformed file, it crashes with Python's raw error. The error doesn't name the failing function or suggest a fix:

```
missing.json   -> FileNotFoundError : [Errno 2] No such file or directory: 'missing.json'
malformed.json -> JSONDecodeError : Illegal trailing comma before end of object: line 7 column 21 (char 134)
```

### Step 2: `load_json_file()`

**What changed:**
- I added a shared `format_error()` helper, so every function reports errors in the same four-line format.
- `load_json_file()` catches `FileNotFoundError` and `JSONDecodeError`. It prints the location and a suggestion, then **re-raises** the error so the failure is never silent.

**Run:** I called it on the valid file, a missing file and the malformed file.

```
--- load_json_file('products.json')
OK: 3 products loaded
--- load_json_file('missing.json')
ERROR in load_json_file(): FileNotFoundError
  Location: File 'missing.json' (current directory: <repo root>)
  Message: [Errno 2] No such file or directory: 'missing.json'
  Suggestion: Check that the file path is correct and the file exists.
(re-raised: FileNotFoundError)
--- load_json_file('malformed.json')
ERROR in load_json_file(): JSONDecodeError
  Location: File 'malformed.json', line 7, column 21
  Message: Illegal trailing comma before end of object: line 7 column 21 (char 134)
  Suggestion: Fix the JSON syntax at line 7 (look for trailing commas or missing quotes).
(re-raised: JSONDecodeError)
```

**Observed:** The same malformed file now produces an error that names the function, the file, the exact line and column, and the likely fix.

**Why it re-raises instead of returning `None`:** `load_json_file()` now handles FileNotFoundError and invalid JSON by printing where the error happened. It then re-raises instead of returning `None`, because without the data nothing else can run. Returning `None` would hide the failure, and the program would crash later with a confusing error in some other function.

### Step 2: `validate_product_data()`

**What changed:**
- The bare `except: pass` is replaced by a specific `except ValidationError` block. It prints the product ID and **every** invalid field, with the reason and the value received.
- `@validator` (Pydantic v1, deprecated) is replaced by `@field_validator`. The "Price must be positive" rule still works the same way.
- `Product.model_validate()` is used instead of `Product(**item)`. A non-dict entry then becomes a clear ValidationError instead of a `TypeError`.

**Run:** I loaded each file with `load_json_file()` and validated each product.

```
=== products.json
OK: P001 Wireless Bluetooth Headphones $99.99
OK: P002 Smart Watch $249.99
OK: P003 Laptop Stand $49.99
=== invalid_products.json
OK: P101 Valid Desk Lamp $29.99
ERROR in validate_product_data(): ValidationError
  Location: product ID 'P102'
  Invalid fields:
    - price: Value error, Price must be positive (got: -5.0)
  Suggestion: Fix the fields above in the input JSON. This product is skipped.
ERROR in validate_product_data(): ValidationError
  Location: product ID 'P103'
  Invalid fields:
    - name: Field required (got: {'id': 'P103', 'category': 'Office', 'price': 12.5})
  Suggestion: Fix the fields above in the input JSON. This product is skipped.
ERROR in validate_product_data(): ValidationError
  Location: product ID 'P104'
  Invalid fields:
    - price: Input should be a valid number, unable to parse string as a number (got: 'cheap')
  Suggestion: Fix the fields above in the input JSON. This product is skipped.
```

**Observed:** The starter code dropped P102–P104 without a word. Now each one is reported with its ID, the field and the reason. The valid product P101 still goes through.

**Why `validate_product_data()` returns `None` instead of re-raising:** One bad product shouldn't stop the other products. The error is still shown, so the failure isn't silent. A bad *file* is different, because nothing can continue without it. Choosing between "stop" and "skip and report" depends on whether the rest of the work can still run.

### Step 2: `create_product_prompt()`, `parse_api_response()`, `format_output()`

**What changed:**
- **`create_product_prompt()`:** the prompt that was hardcoded inside the loop is now a module-level `PROMPT_TEMPLATE` constant. It can be overridden with the `template` parameter. Prices always show two decimals, and an empty feature list shows "none listed" instead of a blank line.
- **`parse_api_response()`:** the starter code used `response.choices[0].message.content` without any check. Now a missing `choices` list, `None` content or blank content each produce a located error and a `ValueError`. Blank text can't end up in the results.
- **`format_output()`:** the result dict is built in one place.

**Run:** No API call was needed. Fake response objects (`types.SimpleNamespace`) have the same shape as a real OpenAI response.

```
=== create_product_prompt(P001)
Create a product description for:
Name: Wireless Bluetooth Headphones
Category: Electronics
Price: $99.99
Features: Bluetooth 5.0, Noise Cancelling, 30hr Battery, Comfortable Fit

Generate a compelling product description.
=== create_product_prompt (no features)
['Price: $5.00', 'Features: none listed']
=== parse_api_response (good)
'Great headphones.'
=== parse_api_response (empty content)
ERROR in parse_api_response(): ValueError
  Location: response.choices[0].message.content
  Message: API returned an empty description
  Suggestion: Retry the request, or check whether the model refused or hit a token limit.
=== parse_api_response (no choices)
ERROR in parse_api_response(): IndexError
  Location: response.choices[0].message.content
  Message: list index out of range
  Suggestion: The API returned an unexpected shape. Print the raw response to inspect it.
=== format_output
{'product_id': 'P001', 'name': 'Wireless Bluetooth Headphones', 'description': 'Great headphones.'}
```

**Observed:** All five Step 2 helpers run and can be tested without network access or an API key. That's the benefit of keeping the API call out of the parsing and formatting logic.

### Step 3: Modularize

**What changed:** The monolithic `generate_product_descriptions()` is gone. `main()` now only orchestrates these single-purpose functions:

| Function | One responsibility | Uses |
|---|---|---|
| `load_and_validate_products(path)` | Load the file and keep the valid products. Error if the `products` key is missing. | `load_json_file`, `validate_product_data` |
| `create_api_client()` | Read `OPENAI_API_KEY` from `.env`. Error if it's missing. | `python-dotenv` |
| `generate_description(product, client, model)` | One product: build the prompt, call the API, parse the response | `create_product_prompt`, `parse_api_response` |
| `process_products(products, client, model)` | Loop over the products. **One failure doesn't stop the others.** | `generate_description`, `format_output` |
| `save_results(results, path)` | Write the JSON. Located error if writing fails. | |
| `main()` | Command-line arguments, call order, summary, exit code | all of the above |

Other checklist items fixed in this step:
- The API key now comes from `.env` instead of the code.
- The model comes from `OPENAI_MODEL`, defaulting to `gpt-4o-mini`. The output path is a `-o` option.
- Every run ends with a "succeeded / failed" summary.
- The exit codes are 0 (all OK), 2 (some products failed) and 1 (the run stopped).

**Run 1: valid input with the real API:** `python product_generator_refactored.py products.json`
```
Validated 3 of 3 products from 'products.json'.
[1/3] Generating description for P001 (Wireless Bluetooth Headphones)...
[2/3] Generating description for P002 (Smart Watch)...
[3/3] Generating description for P003 (Laptop Stand)...
Saved 3 result(s) to 'results.json'.
Done: 3 succeeded, 0 failed (model: gpt-4o-mini).
(exit code 0)
```

**Run 2: mixed valid and invalid input with the real API:** `python product_generator_refactored.py invalid_products.json`. The three invalid products are reported as in the Step 2 run above, so that output isn't repeated here. Then:
```
Validated 1 of 4 products from 'invalid_products.json'.
[1/1] Generating description for P101 (Valid Desk Lamp)...
Saved 1 result(s) to '<scratch>/invalid_results.json'.
Done: 1 succeeded, 0 failed (model: gpt-4o-mini).
(exit code 0)
```

**Run 3: API fails on product 2 of 3 (simulated offline with a fake client):**
```
[1/3] Generating description for P001 (Wireless Bluetooth Headphones)...
[2/3] Generating description for P002 (Smart Watch)...
  -> FAILED for P002: OpenAIError: Connection error (simulated). Continuing with the next product.
[3/3] Generating description for P003 (Laptop Stand)...
Saved 2 result(s) to '<scratch>/partial_results.json'.
saved: ['P001', 'P003'] | failures: [{'product_id': 'P002', 'error': 'OpenAIError: Connection error (simulated)'}]
```
In the starter code, a failure on product 2 lost **all** results, because the file was only written after the loop. Now the successful products are saved and the failure is recorded.

**Runs 4–7: the run stops with a located error and exit code 1:**

| Input | First error line |
|---|---|
| `missing.json` | `ERROR in load_json_file(): FileNotFoundError` |
| `malformed.json` | `ERROR in load_json_file(): JSONDecodeError`, `line 7, column 21` |
| `{"items": []}` (wrong key) | `ERROR in load_and_validate_products(): KeyError`, `top-level key 'products'` |
| Empty `OPENAI_API_KEY` | `ERROR in create_api_client(): OSError`, `OPENAI_API_KEY is not set` |

Each one ends with `Run stopped. See the ERROR message above.`

### Step 4: Error handling for the API and network

**What changed:**
- `generate_description()` wraps the API call. Any `OpenAIError` prints the four-line format, with the product, the model and the HTTP status, then re-raises.
- A new helper, `api_error_suggestion()`, maps **each error type explicitly** to its own fix. Subclasses are checked before their parent classes.
- New: **run-level errors stop the run.** A bad key (401), no access (403) or a wrong model (404) would fail for every product. So `process_products()` stops calling the API instead of repeating the same error N times. Per-product errors (rate limit, timeout, 5xx, empty response) still skip that one product and continue.

**Complete list of error types handled:**

| Error | Where it's caught | Behaviour |
|---|---|---|
| `FileNotFoundError` | `load_json_file()` | Path and current directory printed, run stops |
| `JSONDecodeError` | `load_json_file()` | Line and column printed, run stops |
| Missing `products` key | `load_and_validate_products()` | Run stops |
| Pydantic `ValidationError` | `validate_product_data()` | Each invalid field printed, product skipped |
| Missing `OPENAI_API_KEY` | `create_api_client()` | Run stops before any API call |
| `AuthenticationError` 401 / `PermissionDeniedError` 403 / `NotFoundError` 404 | `generate_description()` | Run-level: stops the API calls, earlier results saved |
| `RateLimitError` 429 / `BadRequestError` 400 / other `APIStatusError` (e.g. 500) | `generate_description()` | Product skipped, run continues |
| `APITimeoutError` / `APIConnectionError` (network) | `generate_description()` | Product skipped, run continues |
| Empty or malformed response | `parse_api_response()` | Product skipped, run continues |
| `OSError` writing the output | `save_results()` | Path printed, run stops |

**Run 8: all 8 OpenAI error types, simulated offline** (excerpt, two of eight):
```
ERROR in generate_description(): RateLimitError
  Location: Product P001 (Wireless Bluetooth Headphones), model 'gpt-4o-mini', HTTP status 429
  Message: Rate limit reached
  Suggestion: Rate limit or quota reached. Wait and retry, or check usage and billing for this key.

ERROR in generate_description(): APIConnectionError
  Location: Product P001 (Wireless Bluetooth Headphones), model 'gpt-4o-mini', HTTP status N/A (no response)
  Message: Connection error.
  Suggestion: Could not reach the OpenAI API. Check your internet connection, VPN or proxy.
```

**Run 9: wrong model name, real API** (`OPENAI_MODEL=gpt-99-does-not-exist`):
```
ERROR in generate_description(): NotFoundError
  Location: Product P101 (Valid Desk Lamp), model 'gpt-99-does-not-exist', HTTP status 404
  Message: Error code: 404 - The model `gpt-99-does-not-exist` does not exist or you do not have access to it.
  Suggestion: The model name may be wrong or unavailable to this key. Check OPENAI_MODEL in .env.
```

**Run 10: invalid key, real API, 3 products** (`OPENAI_API_KEY=sk-invalid-test-key`):
```
[1/3] Generating description for P001 (Wireless Bluetooth Headphones)...
ERROR in generate_description(): AuthenticationError
  Location: Product P001 (Wireless Bluetooth Headphones), model 'gpt-4o-mini', HTTP status 401
  Message: Error code: 401 - Incorrect API key provided: sk-inval*******-key. ...
  Suggestion: Check OPENAI_API_KEY in .env: it is missing, mistyped or revoked.
  -> Stopping: AuthenticationError affects every product. Failed: P001. Not attempted: P002, P003.
Done: 0 succeeded, 3 failed (model: gpt-4o-mini).
(exit code 2)
```

**Run 11: rate limit on product 2 (simulated):** P002 is skipped and P003 still runs. `results: ['P001', 'P003'] | failures: ['P002']`.

**Observed (Step 4):** The first version of the code repeated the 401 error for every product. The Run 10 test showed that this wasted calls and buried the message. The fix uses the same "stop vs. skip" rule as before: if an error would hit every remaining item, stop.

### Step 5: Automated tests

**What changed:** The one-off checks from Steps 2–4 are now a repeatable `pytest` suite, [`tests/test_product_generator.py`](./tests/test_product_generator.py). The OpenAI client is replaced by a small fake (`fake_client`), which returns text or raises a chosen error on the Nth call. The suite runs without an API key or network access.

| Scenario from the lab | Tests |
|---|---|
| Valid JSON works and the output has the starter's shape | `test_load_json_file_valid`, `test_format_output_keeps_starter_shape`, `test_main_happy_path` |
| Missing file → path and suggestion | `test_load_json_file_missing_shows_where`, `test_main_bad_input_exit_code_1` |
| Invalid JSON → line and column | `test_load_json_file_malformed_shows_line_and_column` |
| Invalid product data → which product and field | `test_validate_product_data_invalid_names_product_and_field` (×4), `test_load_and_validate_products_skips_invalid` |
| API errors → type, status, suggestion | `test_api_error_suggestion_is_specific` (×8 types), `test_generate_description_api_error_shows_where` |
| Network errors | `test_generate_description_network_error_has_no_status`, timeout in `test_main_partial_failure_exit_code_2` |
| One failure doesn't lose the other results | `test_process_products_skips_one_failure_and_continues`, `test_main_partial_failure_exit_code_2` |
| Run-level error stops the API calls | `test_process_products_run_level_error_stops` |
| Empty or malformed API response | `test_parse_api_response_rejects_empty_or_malformed` (×5), `test_process_products_empty_response_is_skipped` |
| Missing key, save failure, wrong `products` key | `test_create_api_client_missing_key`, `test_save_results_bad_folder_shows_where`, `test_load_and_validate_products_missing_key` |

**Run:** `pytest -v`, with `OPENAI_API_KEY` removed from the environment:
```
collected 41 items
...
============================== 41 passed in 0.31s ==============================
```

**Do the tests catch regressions?** I broke the code on purpose, in a scratch copy, and reran the suite:

| Deliberate break | Result |
|---|---|
| Removed the `print` in `validate_product_data()` (a silent failure again) | **4 failed**, 37 passed |
| Changed the run-level `break` to `continue` (the 401 is repeated for every product again) | **1 failed**, 40 passed |

**Observed:** The suite fails exactly where the behaviour regresses. A passing run is therefore real evidence, not a suite too weak to catch anything.

### Step 6 (optional): `OpenAIWrapper` with retry and exponential backoff

**What changed:**
- **New [`openai_wrapper.py`](./openai_wrapper.py):** an `OpenAIWrapper` class that owns the OpenAI client, the model, the timeout and the retry policy. It has no imports from the generator, so it can be reused in other projects as is.
- **Only temporary errors are retried:** `RateLimitError` (429), `InternalServerError` (5xx), `APITimeoutError` and `APIConnectionError`. Permanent errors are raised at once, because a retry can't fix them: 401, 403, 404 and 400.
- **Exponential backoff:** waits of `base_delay × 2^(n-1)`, so 1 s, 2 s, 4 s. After `max_retries` it prints "Giving up" and **re-raises** the error, so the Step 4 handling still reports where it failed.
- **SDK hidden retries turned off:** a quick check showed the OpenAI SDK, by default, retries **2 times on its own** and has a **600-second read timeout**. The wrapper sets `max_retries=0` on the SDK client and `timeout=30`, so our class is the only retry layer and a stalled request fails in 30 s, not 10 minutes.
- **Generator updated:** `create_api_client()` now returns an `OpenAIWrapper`. `generate_description(product, api)` and `process_products(products, api)` take the wrapper instead of a raw client plus a model name.
- **Testable without waiting:** `sleep` is a constructor parameter, so tests record the delays instead of waiting.

**Run 12: test suite** (`pytest -q`, no API key):
```
.......................................................                  [100%]
55 passed in 0.22s
```
Wrapper tests ([`tests/test_openai_wrapper.py`](./tests/test_openai_wrapper.py)):
- **Retry then success:** 429, then a timeout, then OK gives 3 calls with sleeps `[1.0, 2.0]`.
- **Give up:** a 5xx every time gives 4 calls, sleeps `[1.0, 2.0, 4.0]`, then a re-raise.
- **No retry for permanent errors:** 401, 403, 404 and 400 each give 1 call and no sleep.
- **Settings:** `max_retries=0` means a single attempt. The real client has its timeout set and the SDK retries are 0.

**Run 13: a real network timeout against the live API** (`timeout=0.001`, `max_retries=2`, `base_delay=0.5`):
```
  Retry 1/2 after APITimeoutError: waiting 0.5s (exponential backoff)...
  Retry 2/2 after APITimeoutError: waiting 1.0s (exponential backoff)...
  Giving up after 3 attempt(s): APITimeoutError.
raised APITimeoutError after 1.5s
```

**Run 14: normal run through the wrapper, real API:** `Done: 3 succeeded, 0 failed (model: gpt-4o-mini).` (exit code 0)

**Limitations:**
- The wrapper doesn't read the server's `Retry-After` header, and it doesn't add random jitter to the delays.
- A 429 caused by **quota exhausted** (billing), not by a rate limit, is also retried, even though waiting won't fix it. It only costs a few seconds before the error is reported.

### Step 7 (optional): Logging

**What changed:**
- Every `print()` is now a `logging` call with a level:

  | Level | Used for |
  |---|---|
  | `INFO` | Progress: loading, validated N of M, generating, saved, done |
  | `WARNING` | A product was skipped; a retry is about to happen |
  | `ERROR` | Every `ERROR in …()` message, giving up after retries, run stopped |
  | `DEBUG` | The prompt, the API request (model, attempt), the response time, token usage |

- `setup_logging()` sends logs to two places:
  - **Console:** clean messages only, at `INFO` by default. `--log-level WARNING` shows only problems.
  - **Log file:** always `DEBUG`, with timestamp, logger name, level and **function:line**. The default path is `logs/product_generator_<timestamp>.log`; `--log-file` sets another.
- `openai_wrapper.py` logs through its own `openai_wrapper` logger, so retries show in the same file.
- The API key is never logged. The client message says only `key loaded: yes`, and a test checks the key doesn't appear in a DEBUG log.
- Calling `setup_logging()` again replaces the handlers instead of adding more, so lines are never printed twice.
- The tests now read log records with pytest's `caplog` instead of stdout. A `tests/conftest.py` fixture removes the handlers after each test.

**Run 15: test suite:**
```
............................................................             [100%]
60 passed in 0.33s
```
The new logging tests check that:
- the file has the levels and `function:line`;
- retries from the wrapper are logged;
- `--log-level WARNING` hides INFO on the console while the file keeps it;
- calling `setup_logging()` twice doesn't duplicate handlers;
- the API key is not in the log.

**Run 16: real API run on `invalid_products.json`.** The console looks the same as before. The log file, [`logs/sample_run.log`](./logs/sample_run.log), adds the timing, location and DEBUG detail (excerpt):
```
2026-12-08 17:15:17,508 - product_generator - INFO - load_json_file:66 - Loading products from 'invalid_products.json'
2026-12-08 17:15:17,508 - product_generator - ERROR - validate_product_data:97 - ERROR in validate_product_data(): ValidationError
  Location: product ID 'P102'
  ...
2026-12-08 17:15:17,508 - product_generator - INFO - load_and_validate_products:178 - Validated 1 of 4 products from 'invalid_products.json'.
2026-12-08 17:15:17,508 - product_generator - DEBUG - create_api_client:195 - API client created (model: gpt-4o-mini, key loaded: yes)
2026-12-08 17:15:17,535 - openai_wrapper - DEBUG - complete:61 - API request: model=gpt-4o-mini, attempt=1, prompt_chars=152
2026-12-08 17:15:24,216 - openai_wrapper - DEBUG - complete:80 - API response OK in 6.68s (attempt 1)
2026-12-08 17:15:24,216 - product_generator - DEBUG - generate_description:247 - Token usage for P101: prompt=44, completion=316
2026-12-08 17:15:24,216 - product_generator - INFO - main:359 - Done: 1 succeeded, 0 failed (model: gpt-4o-mini).
```

**Observed:** Every error line in the log now carries the exact source line (`validate_product_data:97`), which is the lab's "show us WHERE", down to the line number. Timing and token counts make slow or expensive calls visible without adding `print()` calls.

## 3. Final output

[`results.json`](./results.json) was produced by the final happy-path run after Step 6, through `OpenAIWrapper` (`gpt-4o-mini`, 3 of 3 products, exit code 0). Each rerun produces new wording, because the model output isn't deterministic. Its shape is the same as the starter code's output (`product_id`, `name`, `description`). An excerpt:

```json
[
  {
    "product_id": "P001",
    "name": "Wireless Bluetooth Headphones",
    "description": "**Wireless Bluetooth Headphones - Elevate Your Sound Experience**\n\nDiscover the freedom of wireless listening with our **Wireless Bluetooth Headphones**. Priced at just **$99.99**, these headphones ar..."
  },
  ...
]
```

## 4. Reusable rule for my next lab

Never fail silently: if an error stops all the remaining work, stop and say where; if it only affects one item, skip that item, report it, and continue.

## 5. How to run

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
# put OPENAI_API_KEY=... in .env (never commit it); optional: OPENAI_MODEL=...
.venv/bin/python product_generator_refactored.py                       # products.json -> results.json
.venv/bin/python product_generator_refactored.py invalid_products.json -o out.json
.venv/bin/python product_generator_refactored.py --log-level WARNING --log-file logs/run.log   # quiet console, full DEBUG log
.venv/bin/python -m pytest -v                                              # 60 tests, no API key needed
```
