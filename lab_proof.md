# Lab proof: From hacky script to "we could ship this" (Path 2)

## 1. Goal and the artifact I changed

**Goal:** refactor the provided starter script into small, testable functions that never fail silently. Every error must say WHAT happened, WHERE it happened (function, file, line) and what to do about it.

| File | What it is |
|---|---|
| [`product_generator_original.py`](./product_generator_original.py) | Starter code, unchanged (the "before") |
| [`product_generator.py`](./product_generator.py) | Refactored code (the "after") |
| [`test_product_generator.py`](./test_product_generator.py) | 20 pytest tests, no API key needed (fake OpenAI client) |
| [`products.json`](./products.json) | Valid sample data from the instructions |
| [`data/invalid_products.json`](./data/invalid_products.json) | 1 valid product, a negative price, a missing name with a text price, and a string instead of an object |
| [`data/malformed.json`](./data/malformed.json) | Broken JSON (missing comma on line 6) |
| [`data/wrong_key.json`](./data/wrong_key.json) | Valid JSON, but `items` instead of `products` |
| [`evidence/`](./evidence/) | Captured output of every run below |

## 2. Step 1: analysis of the starter code

| # | Issue in the starter | Effect |
|---|---|---|
| 1 | `except: pass` around `Product(**item)` | Invalid products disappear with no message, and the bare `except` also swallows typos and `KeyboardInterrupt` |
| 2 | `data.get('products', [])` | A misspelled key gives 0 products and a "successful" run that writes `[]` |
| 3 | No handling around `open()` / `json.load()` | Missing file or bad JSON gives a raw traceback with no hint which input is wrong |
| 4 | No handling around the API call | One network error or rate limit kills the whole batch, and all finished descriptions are lost because saving happens at the end |
| 5 | `api_key="your-api-key-here"` hardcoded | Secret in source code, and it cannot work as written |
| 6 | One function does load + validate + prompt + API + parse + save | Nothing can be tested alone, and the API cannot be swapped for a fake |
| 7 | Hardcoded model, prompt, input and output paths | Changing any of them means editing the function body |
| 8 | `response.choices[0].message.content` used blindly | An empty or odd response is saved as `null` |
| 9 | `@validator` (Pydantic v1 API) | Deprecated in Pydantic v2; replaced with `@field_validator` |

**Answers to the analysis questions:**
1. Missing file: unhandled `FileNotFoundError` traceback.
2. Invalid JSON: unhandled `JSONDecodeError`.
3. Product validation fails: the product is silently dropped.
4. API call fails: the whole run crashes and nothing is saved.
5. `generate_product_descriptions` does everything.
6. Prompt building, response parsing and output formatting are candidates for helpers.

## 3. Steps 2–3: helper functions and modules

| Concern | Function(s) | Calls the network? |
|---|---|---|
| Load file | `load_json_file()` | no |
| Check file structure | `extract_product_list()` | no |
| Validate one product | `validate_product_data()` | no |
| Load + validate all | `load_and_validate_products()` | no |
| Build prompt | `create_product_prompt()` | no |
| Call OpenAI (retry, backoff) | `OpenAIWrapper.complete()` | **yes, the only place** |
| Parse response | `parse_api_response()` | no |
| Format a result | `format_output()` | no |
| One product end-to-end | `generate_description()` | via the wrapper |
| Batch, continue on per-product errors | `process_products()` | via the wrapper |
| Save | `save_results()` | no |
| Orchestration | `generate_product_descriptions()`, `main()` | – |
| Error format | `report_error()`, `raised_at()` | – |

Configuration that was hardcoded is now constants or CLI flags: `--model`, `-o/--output`, and the input path. The API key comes from `.env` through `python-dotenv` and is never in the code or the repo.

## 4. Step 4: error handling

All handled errors use one format, built by `report_error()`:

```
ERROR in <function>(): <ErrorType>
  Location: <file / product / index>
  Raised at: <file.py:line in func()>
  Message: <what went wrong>
  Suggestion: <what to do>
```

| Error | Where it is handled | Behaviour |
|---|---|---|
| `FileNotFoundError`, `IsADirectoryError`, `PermissionError`, `UnicodeDecodeError` | `load_json_file` | report, re-raise, exit 1 |
| `JSONDecodeError` (line and column) | `load_json_file` | report, re-raise, exit 1 |
| Wrong structure (`KeyError` / `TypeError`) | `extract_product_list` | report, re-raise, exit 1 |
| Pydantic `ValidationError` (every invalid field) | `validate_product_data` | report, skip the product, count it |
| Temporary API errors: `APIConnectionError`, `APITimeoutError`, `RateLimitError`, `InternalServerError` | `OpenAIWrapper.complete` | retry 3× with 1s, 2s backoff |
| Any `APIError` (status code included) | `generate_description` | report with product name and ID |
| Errors that hit every product: `AuthenticationError`, `PermissionDeniedError`, `NotFoundError` | `process_products` | stop the whole run, exit 1 |
| Other per-product API/parse errors | `process_products` | record as a failure, continue, exit 2 at the end |
| Empty or malformed response | `parse_api_response` | report, raise `ValueError` |
| Write errors | `save_results` | report, re-raise |

Logging (optional Step 7) goes to the console and to `logs/product_generator_<timestamp>.log`. `-v` adds the raw API responses at DEBUG level. A sample log is in [`evidence/sample_log/`](./evidence/sample_log/).

## 5. Step 5: runs and their evidence

| Run (input) | Command | Result | Evidence |
|---|---|---|---|
| Valid data, real OpenAI API | `python product_generator.py products.json -o evidence/results.json` | 3/3 descriptions, exit 0 | [run_valid.txt](./evidence/run_valid.txt), [results.json](./evidence/results.json) |
| Missing file | `python product_generator.py nope.json` | `ERROR in load_json_file(): FileNotFoundError` with path and cwd, exit 1 | [run_missing_file.txt](./evidence/run_missing_file.txt) |
| Malformed JSON | `python product_generator.py data/malformed.json` | `JSONDecodeError` at line 7, column 7: "Expecting ',' delimiter", exit 1 | [run_malformed.txt](./evidence/run_malformed.txt) |
| Wrong top-level key | `python product_generator.py data/wrong_key.json` | `missing key 'products' (found keys: ['items'])`, exit 1 | [run_wrong_key.txt](./evidence/run_wrong_key.txt) |
| Invalid products | `python product_generator.py data/invalid_products.json` | 3 products reported field by field and skipped, 1 generated, exit 0 | [run_invalid_products.txt](./evidence/run_invalid_products.txt) |
| Wrong API key | `OPENAI_API_KEY=sk-invalid… python product_generator.py` | `AuthenticationError [status 401]`, stops after the first product, exit 1 | [run_bad_api_key.txt](./evidence/run_bad_api_key.txt) |
| Unknown model | `python product_generator.py --model gpt-does-not-exist` | `NotFoundError [status 404]`, stops, exit 1 | [run_bad_model.txt](./evidence/run_bad_model.txt) |
| Network down (base URL pointed at a dead port) | `OPENAI_BASE_URL=http://127.0.0.1:9/v1 python product_generator.py` | 2 retries per product, each reported, run continues, exit 2 | [run_network_error.txt](./evidence/run_network_error.txt) |
| Unit tests (fake client, no network) | `python -m pytest -v` | **20 passed** | [pytest_output.txt](./evidence/pytest_output.txt) |

Example: one invalid product in the input, and what the program prints:

```json
{ "id": "P103", "category": "Office", "price": "cheap" }
```
```
ERROR in validate_product_data(): ValidationError
  Location: products[2], product ID: P103
  Raised at: main.py:… in __init__()
  Message: 2 invalid field(s):
    - name: Field required (got {...})
    - price: Input should be a valid number, unable to parse string as a number (got 'cheap')
  Suggestion: Fix the invalid fields above; this product is skipped
```

## 6. Final output

[`evidence/results.json`](./evidence/results.json), first entry (generated with `gpt-4o-mini`):

```json
{
  "product_id": "P001",
  "name": "Wireless Bluetooth Headphones",
  "description": "Experience unparalleled sound quality and comfort with our Wireless Bluetooth Headphones. Featuring cutting-edge Bluetooth 5.0 technology and advanced noise-cancelling capabilities, ..."
}
```

## 7. Failure / limitation I hit

- **Found during testing:** in the network-down run, every product failed and the program still **exited with code 0**. A scheduler or CI job would have treated that as success. I fixed it: any failed product now gives **exit code 2**, and a test covers this (`test_partial_failure_exit_code_is_nonzero`).
- **Still open:**
  - Products skipped by validation still give exit 0. They are reported and counted, but a strict mode (`--fail-on-invalid`) would be better for production.
  - Results are saved only at the end, so a crash in the middle of a long batch loses the work done so far.
  - For Pydantic errors, "Raised at" points into Pydantic (`main.py`), not my code. The `Location` line (index and product ID) is the useful part there.
- **Environment note:** the installed OpenAI SDK depends on `httpx2` instead of `httpx`, so the test file imports whichever one is available.

## 8. Reusable rule for my next lab

> **Keep the network at the edge and inject it.** If only one small class talks to the API and it is passed in as a parameter, every other function can be tested in milliseconds with a fake, and every error can be reported where it happens.

## How to run

```bash
pip install openai pydantic python-dotenv pytest
echo "OPENAI_API_KEY=sk-..." > .env       # .env is gitignored
python product_generator.py               # reads products.json, writes results.json
python -m pytest -v                       # no key needed
```
