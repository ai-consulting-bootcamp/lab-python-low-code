# Lab Proof – M2.02 From hacky script to "we could ship this"

**Student:** Mariana Malpartida
**Path chosen:** Path 2 (refactor the provided starter code) + optional Steps 6 (API wrapper) and 7 (logging).
Optional Step 8 (refactor my M1.05 code) is planned but not included in this submission.

## 1. Lab goal and the artifact I changed

**Goal:** turn a working but messy script into code that is modular, testable and never fails silently. When something breaks, it must say WHAT went wrong, WHERE (function, file, product) and HOW to fix it.

**Artifact changed:** [`starter_code.py`](./starter_code.py) (kept unchanged as the "before") → refactored in [`refactoring_lab.ipynb`](./refactoring_lab.ipynb) step by step → final version in [`product_generator_refactored.py`](./product_generator_refactored.py).

| Before (starter) | After (refactored) |
|---|---|
| 1 function does everything (load, validate, prompt, API, parse, save) | 5 helpers + 4 single-purpose functions + `main()` that only orchestrates |
| `except: pass` drops invalid products silently | Each invalid product is reported with the field and reason |
| No error handling for files, JSON or API | 5 error types handled explicitly, all in the same format |
| One API failure crashes the batch, nothing saved | Failed product is reported, the batch continues, the rest is saved |
| API key and `gpt-4` hardcoded | Key from `.env`, model `gpt-4o-mini` in one constant |
| Client created inside the function (untestable) | Client passed in, so fake clients test every error for free |
| Pydantic V1 `@validator` (deprecation warning) | Pydantic V2 `Field(gt=0)` |
| — | `OpenAIWrapper` with retry + exponential backoff (Step 6) |
| — | Logging to console and `product_generator.log` (Step 7) |

**Refactoring checklist (Step 1):** 8 issues found, including 2 of my own beyond the lab questions (unused imports / deprecated validator, and a missing `"products"` key processed silently as 0 products). Full list in the notebook, Step 1.

## 2. One input/run and the evidence it produced

**Baseline (original code, Step 1):**
- `python starter_code.py` → 20-line `openai.AuthenticationError: 401` traceback, no `results.json` saved.
- `invalid_products.json` (3 products) → `Input products: 3 | Kept: 1`, with **no message** about P101 (negative price) or P102 (missing name).

**Refactored, same invalid input:**
```
ERROR in validate_product_data(): ValidationError
  Location: Product ID 'P101'
  Message: price: Input should be greater than 0
  Suggestion: Fix the invalid fields in the input JSON
ERROR in validate_product_data(): ValidationError
  Location: Product ID 'P102'
  Message: name: Field required
  Suggestion: Fix the invalid fields in the input JSON
Validated 1 of 3 products from 'invalid_products.json'
```

**Test suite (Step 5), all scenarios in one run:**

| Scenario | Expected | Got | Result |
|---|---|---|---|
| Valid data | completed, 3 saved | completed, 3 saved | ✅ PASS |
| Missing file | raised FileNotFoundError | raised FileNotFoundError | ✅ PASS |
| Malformed JSON | raised JSONDecodeError | raised JSONDecodeError | ✅ PASS |
| No 'products' key | raised KeyError | raised KeyError | ✅ PASS |
| Invalid product data | completed, 1 saved | completed, 1 saved | ✅ PASS |
| API rate limit (429) | completed, 2 saved | completed, 2 saved | ✅ PASS |
| Network error | completed, 2 saved | completed, 2 saved | ✅ PASS |

API and network errors were simulated with fake clients that raise OpenAI's real error classes. One **real** API error was also tested (wrong key, a real call rejected by OpenAI):
```
ERROR in generate_description(): AuthenticationError
  Location: Product 'Wireless Bluetooth Headphones' (ID: P001), status code 401
  Message: Error code: 401 - Incorrect API key provided: sk-this-********rong. ...
  Suggestion: 401 = check API key in .env | 429 = rate limit or no credit, wait and retry | 5xx = OpenAI problem, retry later
Stopping: the API key is invalid, so every remaining product would fail too.
```
Same mistake as the baseline: 20-line traceback before → 5-line explanation after.

**API wrapper (Step 6):** rate limit twice → recovered on attempt 3. Connection error on every attempt → gave up after 3, the batch still saved 2 of 3. Wrong key → 1 call, no retries.

**Error types covered:** FileNotFoundError, JSONDecodeError, Pydantic ValidationError, OpenAI APIError (401, 429, 5xx), network errors (timeout, connection), plus file-saving errors, a missing `"products"` key, a missing API key and empty model responses.

## 3. Final output

Command: `python product_generator_refactored.py products.json results.json`

Output: [`results.json`](./results.json) with 3 descriptions (P001, P002, P003), audit trail in [`product_generator.log`](./product_generator.log):
```
INFO  - === Run started: products.json → results.json ===
INFO  - Validated 3 of 3 products from 'products.json'
INFO  - Generating description for P001 – Wireless Bluetooth Headphones
DEBUG - API response for P001: 1383 characters
...
INFO  - Descriptions: 3 succeeded, 0 failed
INFO  - Saved 3 results to 'results.json'
INFO  - === Run finished ===
```
A failing run (`missing.json`) logs the error with its location and exits cleanly with code 1, with no traceback.

## 4. Failures and limitations I hit

- **Bug found by testing:** the "no products key" test **passed but printed nothing**. The explanation was inside the `KeyError` and never shown, so the failure was still silent. Fixed by printing before raising.
- **Two more silent failures found while building the final script:** (1) a missing API key gave a raw OpenAI traceback, now handled by `create_api_client()`; (2) if every product failed, the script still said "Run finished" and **overwrote `results.json` with `[]`**. Now it stops with a `NoResults` error and leaves the previous file untouched.
- **Environment issue:** `import httpx` failed in `bootcamp-env` even though `openai` depends on it. Fixed with `%pip install httpx` (installs into the notebook's own kernel).
- **Error locations depend on the Python version:** Python 3.11 reports the trailing comma in `malformed.json` at line 8, column 5 (the `}` after it), not on line 7 where the comma is. A location points to where the parser noticed the problem, which can be just after the real mistake.
- **Limitation (not fixed on purpose):** descriptions come back in inconsistent formats (P002 repeats name/category/price as headers, the others start with a bold title). The cause is the starter's prompt, which I kept unchanged because refactoring should not change behaviour. Next improvement: a prompt that asks for one fixed format.
- **Not done:** optional Step 8 (refactor my M1.05 code). The analysis is done (7 issues, including silent JSON parse errors and double retries); the implementation is planned for a follow-up.

## 5. One reusable rule for my next lab

**A test that only checks the error *type* can pass while the user still sees nothing. Print the message before raising, and read the test output, not just PASS/FAIL.** Testing, not reading the code, found 3 of the silent failures in this lab.

## Files

| File | What it is |
|---|---|
| [`refactoring_lab.ipynb`](./refactoring_lab.ipynb) | Step-by-step refactoring with Observation cells (Steps 1–7) |
| [`product_generator_refactored.py`](./product_generator_refactored.py) | Final "we could ship this" version with wrapper and logging |
| [`starter_code.py`](./starter_code.py) | Original starter code, unchanged (before) |
| [`products.json`](./products.json) | Lab's valid sample data |
| [`invalid_products.json`](./invalid_products.json) | Test: negative price, missing name, 1 valid product |
| [`malformed.json`](./malformed.json) | Test: invalid JSON syntax (trailing comma) |
| [`no_products.json`](./no_products.json) | Test: valid JSON without a `"products"` key |
| [`results.json`](./results.json) | Final output: 3 generated descriptions |
| [`product_generator.log`](./product_generator.log) | Log of a successful run and a failing run |
